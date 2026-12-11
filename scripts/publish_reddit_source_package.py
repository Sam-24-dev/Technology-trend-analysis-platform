"""Reconcile one admitted Sunday package without changing the producer checkout."""

import argparse
from datetime import date, datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time as clock
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_reddit_package_admission import REPOSITORY, admit  # noqa: E402
from check_reddit_package_admission import git as read_git  # noqa: E402
from prepare_reddit_producer import clean_main  # noqa: E402
from reddit_publication_process import run_command  # noqa: E402

ORIGIN = f"https://github.com/{REPOSITORY}"
SHA = re.compile(r"[0-9a-f]{40}")


class ObservationUnavailable(Exception):
    """A failed command is not proof that a remote object is absent."""


class CreationRejected(ObservationUnavailable):
    """A definite rejection requires observation, not another create."""


def utc_now():
    return datetime.now(timezone.utc)


def window(sunday):
    key = date.fromisoformat(sunday)
    if key.weekday() != 6 or key.isoformat() != sunday:
        raise ValueError("Invalid Sunday publication window")
    start = datetime.combine(key + timedelta(days=1), time(2), timezone.utc)
    return start, start + timedelta(hours=4, minutes=30)


def require_window(key, now):
    start, end = window(key)
    if not start <= now < end:
        raise ValueError("Publication window closed; retain commit and inspect before the next Sunday")
    return end


def branch_for(key):
    start, _ = window(key)
    return "reddit-source-" + start.strftime("%Y%m%d")


def check_origin(root):
    for args in (("remote", "get-url", "--all", "origin"),
                 ("remote", "get-url", "--all", "--push", "origin")):
        urls = read_git(root, *args).decode().splitlines()
        if len(urls) != 1 or urls[0] not in (ORIGIN, ORIGIN + ".git"):
            raise ValueError("Unexpected Reddit publication origin")


def run_remote(root, key, *args):
    now = utc_now()
    end = require_window(key, now)
    try:
        result = run_command(
            args, cwd=root,
            timeout=min(20, (end - now).total_seconds()),
            env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never", GH_PROMPT_DISABLED="1"),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ObservationUnavailable from exc
    if result.returncode and args[0] == "gh" and "POST" in args:
        status = re.search(rb"HTTP ([45][0-9]{2})\b", result.stderr)
        if status and status[1] in (b"401", b"403", b"404", b"422"):
            raise CreationRejected(status[1].decode())
    if result.returncode:
        raise ObservationUnavailable
    return result.stdout


def remote_refs(root, key, branch):
    names = ("refs/heads/main", f"refs/heads/{branch}")
    refs = {}
    for line in run_remote(root, key, "git", "ls-remote", "--refs", "origin", *names).decode().splitlines():
        sha, sep, name = line.partition("\t")
        if not sep or not SHA.fullmatch(sha) or name not in names or name in refs:
            raise ObservationUnavailable
        refs[name] = sha
    if names[0] not in refs:
        raise ObservationUnavailable
    return refs[names[0]], refs.get(names[1])


def pull_requests(root, key, branch, head):
    query = urlencode({"state": "all", "head": f"{REPOSITORY.split('/')[0]}:{branch}", "per_page": 100})
    raw = run_remote(root, key, "gh", "api", "--hostname", "github.com", "--method", "GET",
                     "--paginate", "--slurp", f"repos/{REPOSITORY}/pulls?{query}")
    try:
        pages = json.loads(raw)
        if not isinstance(pages, list) or not pages or any(not isinstance(p, list) for p in pages):
            raise ObservationUnavailable
        if any(len(p) != 100 for p in pages[:-1]) or len(pages[-1]) >= 100:
            raise ObservationUnavailable
        items = [p for page in pages for p in page]
        if not items:
            return None
        if len(items) != 1:
            raise ValueError("More than one PR for this Sunday branch; inspect manually")
        pr = items[0]
        number, state = pr["number"], pr["state"]
        url = f"{ORIGIN}/pull/{number}"
        if (type(number) is not int or number <= 0 or state not in ("open", "closed")
                or pr["html_url"] != url or pr["head"]["ref"] != branch
                or pr["head"]["repo"]["full_name"] != REPOSITORY or pr["head"]["sha"] != head
                or pr["base"]["ref"] != "main" or pr["base"]["repo"]["full_name"] != REPOSITORY):
            raise ValueError("PR identity conflict; do not publish another PR")
        if state == "closed" and not pr["merged_at"]:
            raise ValueError("PR was closed without merge; do not reopen automatically")
        if state == "open" and pr["auto_merge"] is not None:
            raise ValueError("PR already has auto-merge configured; inspect manually")
        return url
    except (TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        raise ObservationUnavailable from exc


def verify_package(root, pending, now):
    key, base, head = (pending[k] for k in ("window", "base", "head"))
    if pending["branch"] != branch_for(key) or not all(SHA.fullmatch(s) for s in (base, head)):
        raise ValueError("Unexpected pending publication identity")
    if read_git(root, "rev-parse", "--verify", f"refs/heads/{pending['branch']}").decode().strip() != head:
        raise ValueError("Retained branch does not match the admitted commit")
    if read_git(root, "rev-list", "--parents", "-n", "1", head).decode().split() != [head, base]:
        raise ValueError("Pending commit does not have the admitted base as its sole parent")
    require_window(key, now)
    if admit(root, base, head, now=now)["classification"] != "source-package":
        raise ValueError("Pending commit is not an eligible source package")


def before_write(root, pending, prepared):
    check_origin(root)
    if clean_main(root) != prepared or prepared != pending["base"]:
        raise ValueError("Prepared main changed or package base is no longer current")
    verify_package(root, pending, utc_now())


def run_write(root, pending, operation, *args):
    marker = root / "automation" / "state" / f"{pending['branch']}.inflight"
    try:
        with marker.open("x", encoding="utf-8") as stream:
            json.dump({**pending, "operation": operation}, stream)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError as exc:
        raise ValueError("Publication in-flight marker exists; process termination is UNKNOWN. Inspect the process, branch and PR before recovery") from exc
    try:
        result = run_remote(root, pending["window"], *args)
    except ObservationUnavailable:
        # run_remote only classifies an uncertain response after process cleanup succeeded.
        marker.unlink()
        raise
    marker.unlink()
    return result


def reconcile(root, pending, prepared):
    key, branch, base, head = (pending[k] for k in ("window", "branch", "base", "head"))
    sent = False
    rejection = None
    # Reobserve after every write, including a timeout or a rejected request.
    for attempt in range(5):
        require_window(key, utc_now())
        try:
            main, tip = remote_refs(root, key, branch)
            if tip not in (None, head):
                raise ValueError("Remote branch has a different SHA; do not overwrite it")
            pr = pull_requests(root, key, branch, head)
            if pr:
                return pr
            if rejection:
                raise ValueError(f"GitHub rejected PR creation (HTTP {rejection}); inspect the exact branch and PR")
            if sent and tip is None:
                raise ValueError("Published branch disappeared during reconciliation")
            if attempt == 4:
                break
            if main != base:
                raise ValueError("Remote main differs from the admitted base; retain commit")
            before_write(root, pending, prepared)
            if tip is None:
                run_write(root, pending, "push", "git", "-c", "remote.origin.mirror=false", "push",
                           "--no-follow-tags", "--recurse-submodules=no",
                           f"--force-with-lease=refs/heads/{branch}:",
                           "origin", f"{head}:refs/heads/{branch}")
            else:
                sent = True
                run_write(root, pending, "create_pr", "gh", "api", "--hostname", "github.com", "--method", "POST",
                           f"repos/{REPOSITORY}/pulls", "-f", f"head={branch}", "-f", "base=main",
                           "-f", f"title=chore(data): refresh reddit source package {window(key)[0].date()}",
                           "-f", f"body=Verified Reddit source package commit: {head}. Manual review and merge.")
        except ObservationUnavailable as exc:
            if isinstance(exc, CreationRejected):
                rejection = str(exc)
            now = utc_now()
            end = require_window(key, now)
            if attempt < 4:
                clock.sleep(min(15, (end - now).total_seconds()))
    raise ValueError("Publication could not be confirmed; keep the pending record and inspect the exact branch/PR")


def run(root, key, prepared, head=None):
    require_window(key, utc_now())
    if not SHA.fullmatch(prepared) or clean_main(root) != prepared:
        raise ValueError("Publication requires clean prepared main")
    check_origin(root)
    branch = branch_for(key)
    path = root / "automation" / "state" / f"{branch}.json"
    temporary = path.with_suffix(".tmp")
    marker = path.with_suffix(".inflight")
    for candidate in (path.parent.parent, path.parent, path, temporary, marker):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Publication state cannot use a link or reparse point")
        if (candidate in (path, temporary, marker) and not stat.S_ISREG(info.st_mode)
                or candidate not in (path, temporary, marker) and not stat.S_ISDIR(info.st_mode)):
            raise ValueError("Unexpected publication state file type")
    if marker.exists():
        raise ValueError("Publication in-flight marker exists; process termination is UNKNOWN. Inspect the process, branch and PR before recovery")
    if temporary.exists():
        raise ValueError("Publication record was interrupted; preserve it and inspect before retrying")
    if head is not None:
        pending = {"window": key, "branch": branch, "base": prepared, "head": head}
        verify_package(root, pending, utc_now())
        if path.exists():
            raise ValueError("Pending publication already exists; do not replace it")
        path.parent.mkdir(exist_ok=True)
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(pending, stream)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.rename(path)
    elif not path.exists():
        return None
    pending = json.loads(path.read_bytes())
    if pending["window"] != key:
        raise ValueError("Pending record belongs to another window")
    verify_package(root, pending, utc_now())
    return reconcile(root, pending, prepared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--window", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head")
    args = parser.parse_args()
    try:
        url = run(args.root, args.window, args.base, args.head)
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        message = str(exc) if type(exc) is ValueError else type(exc).__name__
        print(f"Publication stopped: {message}. Preserve local evidence; check the branch and PR before retrying.",
              file=sys.stderr)
        return 1
    print(url if url is not None else "NO_PENDING_PUBLICATION")
    return 0


if __name__ == "__main__":
    sys.exit(main())
