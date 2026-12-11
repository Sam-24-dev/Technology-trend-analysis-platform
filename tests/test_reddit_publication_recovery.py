"""A real Git commit and bare remote, with no GitHub or Reddit traffic."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.reddit_etl import write_source_package_receipt
from backend.reddit_source_package import REDDIT_SCOPE
from scripts import publish_reddit_source_package as publisher

KEY = "2026-12-06"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, timeout=15).stdout


@pytest.fixture
def delivery(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    root = tmp_path / "producer"
    remote = tmp_path / "remote.git"
    root.mkdir()
    remote.mkdir()
    git(remote, "init", "--bare")
    git(root, "init", "-b", "main")
    git(root, "config", "user.name", "Fixture")
    git(root, "config", "user.email", "fixture@example.invalid")
    git(root, "config", "core.hooksPath", str(root / ".git" / "hooks"))
    git(root, "config", "core.autocrlf", "false")
    git(root, "remote", "add", "origin", str(remote))
    (root / ".gitignore").write_text("automation/state/\n", encoding="ascii")
    (root / "automation").mkdir()
    (root / "automation" / "main").touch()
    (root / "datos").mkdir()
    sentiment = root / "datos/reddit_sentimiento_frameworks.csv"
    topics = root / "datos/reddit_temas_emergentes.csv"
    sentiment.write_bytes(b"framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\nPython,6,3,3,0,50,50,0\n")
    topics.write_bytes(b"tema,menciones\nPython,700\n")
    git(root, "add", ".")
    git(root, "commit", "-m", "test: prepare baseline")
    base = git(root, "rev-parse", "HEAD").decode().strip()
    git(root, "push", "origin", "main")
    branch = publisher.branch_for(KEY)
    work = tmp_path / "package"
    git(root, "worktree", "add", "-b", branch, str(work), base)
    (work / "datos/reddit_temas_emergentes.csv").write_bytes(b"tema,menciones\nPython,800\n")
    start, end = publisher.window(KEY)
    finish = start + timedelta(minutes=5)
    write_source_package_receipt(work, start, finish, start, list(REDDIT_SCOPE), 800)
    git(work, "add", "datos")
    git(work, "commit", "-m", "test: create source package")
    head = git(work, "rev-parse", "HEAD").decode().strip()
    git(root, "worktree", "remove", str(work))
    def check_fixture_origin(cwd):
        assert cwd == root
        for flags in ((), ("--push",)):
            urls = git(root, "remote", "get-url", "--all", *flags, "origin").decode().splitlines()
            assert urls == [str(remote)]

    def local_git(args, *, cwd, timeout, env):
        assert args[:2] == ("git", "ls-remote") or args[:4] == ("git", "-c", "remote.origin.mirror=false", "push")
        check_fixture_origin(cwd)
        return subprocess.run(args, cwd=cwd, timeout=timeout, stdin=subprocess.DEVNULL,
                              capture_output=True, env=dict(env, GIT_ALLOW_PROTOCOL="file"))

    monkeypatch.setattr(publisher, "check_origin", check_fixture_origin)
    monkeypatch.setattr(publisher, "run_command", local_git)
    monkeypatch.setattr(publisher.clock, "sleep", lambda _seconds: None)
    return root, remote, base, branch, head, finish, end


@pytest.mark.parametrize("scenario", [
    "normal", "pr_uncreated", "pr_response_lost", "push_response_lost", "ambiguous",
    "other_sha", "raced_branch", "expired", "at_cutoff", "cross_cutoff", "retry_cutoff", "incomplete", "closed", "rejected",
])
def test_reconcile_admitted_commit(delivery, monkeypatch, scenario):
    root, remote, base, branch, head, now, end = delivery
    writes = []
    pr = None
    pr_url = f"{publisher.ORIGIN}/pull/17"
    ref = f"refs/heads/{branch}"

    def matching_pr():
        return {"number": 17, "state": "open", "auto_merge": None, "html_url": pr_url,
                "head": {"ref": branch, "sha": head, "repo": {"full_name": publisher.REPOSITORY}},
                "base": {"ref": "main", "repo": {"full_name": publisher.REPOSITORY}}}

    if scenario in {"other_sha", "closed"}:
        present = base if scenario == "other_sha" else head
        git(root, "push", "origin", f"{present}:{ref}")
    if scenario == "closed":
        pr = dict(matching_pr(), state="closed", merged_at=None)
    assert publisher.window(KEY) == (
        datetime(2026, 12, 7, 2, tzinfo=timezone.utc),
        datetime(2026, 12, 7, 6, 30, tzinfo=timezone.utc),
    )
    if scenario == "expired":
        now += timedelta(days=7)
    if scenario == "at_cutoff":
        now = end
    if scenario == "incomplete":
        git(root, "update-ref", ref, base, head)
        head = base
    if scenario == "cross_cutoff":
        now = end - timedelta(seconds=1)
    create_count = 0
    monkeypatch.setattr(publisher, "utc_now", lambda: now)

    real_remote = publisher.run_remote

    def remote_command(cwd, key, *args):
        nonlocal pr, now, create_count
        assert cwd == root and key == KEY
        if args[:2] == ("git", "ls-remote"):
            return real_remote(cwd, key, *args)
        pending = json.loads((root / "automation/state" / f"{branch}.json").read_bytes())
        assert pending == {"base": base, "branch": branch, "head": head, "window": KEY}
        if args[0] == "git":
            publisher.require_window(key, now)
            assert (root / "automation/state" / f"{branch}.inflight").is_file()
            assert args[-2:] == ("origin", f"{head}:{ref}")
            assert f"--force-with-lease={ref}:" in args
            assert publisher.clean_main(root) == base
            writes.append("push")
            if scenario == "raced_branch":
                git(remote, "update-ref", ref, base)
            real_remote(cwd, key, *args)
            if scenario == "push_response_lost":
                raise publisher.ObservationUnavailable
            return b""
        assert args[:4] == ("gh", "api", "--hostname", "github.com")
        if "GET" in args:
            query = parse_qs(urlsplit(args[-1]).query)
            assert query == {"state": ["all"], "head": [f"Sam-24-dev:{branch}"], "per_page": ["100"]}
            assert "--paginate" in args and "--slurp" in args
            if scenario == "ambiguous":
                return b"[null]"
            if scenario == "cross_cutoff":
                now = end
            return json.dumps([[pr] if pr else []]).encode()
        publisher.require_window(key, now)
        assert "POST" in args and "base=main" in args and f"head={branch}" in args
        assert (root / "automation/state" / f"{branch}.inflight").is_file()
        assert git(remote, "rev-parse", ref).decode().strip() == head
        writes.append("create")
        create_count += 1
        if scenario == "retry_cutoff":
            now = end
            raise publisher.ObservationUnavailable
        if scenario == "rejected":
            raise publisher.CreationRejected("422")
        if scenario == "pr_uncreated" and create_count == 1:
            raise publisher.ObservationUnavailable
        assert pr is None
        pr = matching_pr()
        if scenario == "pr_response_lost":
            raise publisher.ObservationUnavailable
        return b"{}"

    monkeypatch.setattr(publisher, "run_remote", remote_command)
    blocked = {"ambiguous", "other_sha", "expired", "at_cutoff", "cross_cutoff", "incomplete", "closed"}
    if scenario == "raced_branch":
        with pytest.raises(ValueError, match="Remote branch has a different SHA"):
            publisher.run(root, KEY, base, head)
        assert writes == ["push"]
        assert git(remote, "rev-parse", ref).decode().strip() == base
        assert pr is None
    elif scenario in {"retry_cutoff", "rejected"}:
        message = "Publication window closed" if scenario == "retry_cutoff" else "HTTP 422"
        with pytest.raises(ValueError, match=message):
            publisher.run(root, KEY, base, head)
        assert writes == ["push", "create"]
        assert (root / "automation/state" / f"{branch}.json").is_file()
        assert not pr and git(remote, "rev-parse", ref).decode().strip() == head
    elif scenario in blocked:
        with pytest.raises(ValueError):
            publisher.run(root, KEY, base, head)
        assert writes == []
    else:
        assert publisher.run(root, KEY, base, head) == pr_url
        expected = ["push", "create"] + (["create"] if scenario == "pr_uncreated" else [])
        assert writes == expected
        # Restart from disk, not from the create response.
        assert publisher.run(root, KEY, base) == pr_url
        assert writes == expected
        assert git(remote, "rev-parse", ref).decode().strip() == head
    assert git(remote, "rev-parse", "refs/heads/main").decode().strip() == base
    assert publisher.clean_main(root) == base
    assert not (root / "automation/state" / f"{branch}.inflight").exists()


@pytest.mark.parametrize("failure", ["interrupt", "unknown"])
@pytest.mark.parametrize("write", ["push", "post"])
def test_inflight_survives_interruption_and_blocks_only_its_window(delivery, monkeypatch, failure, write):
    root, remote, base, branch, head, now, _ = delivery
    marker = root / "automation/state" / f"{branch}.inflight"
    ref = f"refs/heads/{branch}"
    if write == "post":
        git(root, "push", "origin", f"{head}:{ref}")
    calls = []
    local_command = publisher.run_command

    def command(args, **kwargs):
        if args[:2] == ("git", "ls-remote"):
            return local_command(args, **kwargs)
        if args[0] == "gh" and "GET" in args:
            return subprocess.CompletedProcess(args, 0, b"[[]]", b"")
        calls.append("push" if args[0] == "git" else "post")
        assert marker.is_file()
        if failure == "interrupt":
            raise KeyboardInterrupt
        raise RuntimeError("Owned publication process termination is UNKNOWN; do not retry")

    monkeypatch.setattr(publisher, "utc_now", lambda: now)
    monkeypatch.setattr(publisher, "run_command", command)
    with pytest.raises(KeyboardInterrupt if failure == "interrupt" else RuntimeError):
        publisher.run(root, KEY, base, head)
    pending = (root / "automation/state" / f"{branch}.json").read_bytes()
    evidence = marker.read_bytes()
    assert calls == [write] and evidence
    with pytest.raises(ValueError, match="termination.*UNKNOWN|in.flight"):
        publisher.run(root, KEY, base)
    assert calls == [write] and marker.read_bytes() == evidence
    assert (root / "automation/state" / f"{branch}.json").read_bytes() == pending
    next_key = "2026-12-13"
    now = publisher.window(next_key)[0] + timedelta(minutes=5)
    assert publisher.run(root, next_key, base) is None
    assert marker.read_bytes() == evidence and calls == [write]


def test_inflight_survives_abrupt_process_exit(tmp_path, monkeypatch):
    state = tmp_path / "automation/state"
    state.mkdir(parents=True)
    root = str(tmp_path)
    source = str(Path(__file__).resolve().parents[1])
    program = (
        "import os,sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
        "from scripts import publish_reddit_source_package as p; "
        "p.run_remote=lambda *a: os._exit(73); "
        "p.run_write(Path(sys.argv[2]),{'window':'2026-12-06','branch':'reddit-source-20261207',"
        "'base':'a'*40,'head':'b'*40},'push','fixture')"
    )
    result = subprocess.run([sys.executable, "-I", "-B", "-c", program, source, root],
                            capture_output=True, timeout=30, check=False)
    assert result.returncode == 73
    marker = state / "reddit-source-20261207.inflight"
    pending = json.loads(marker.read_bytes())
    assert pending["operation"] == "push" and pending["window"] == KEY
    monkeypatch.setattr(publisher, "run_remote", lambda *_args: pytest.fail("must not launch another command"))
    with pytest.raises(ValueError, match="in.flight"):
        publisher.run_write(tmp_path, pending, "push", "fixture")
    assert json.loads(marker.read_bytes()) == pending


def test_previous_window_marker_does_not_block_new_valid_package(delivery, tmp_path, monkeypatch):
    root, remote, base, old_branch, _, _, _ = delivery
    state = root / "automation/state"
    state.mkdir(parents=True)
    old_marker = state / f"{old_branch}.inflight"
    old_marker.write_bytes(b"previous-window-evidence")
    key = "2026-12-13"
    now = publisher.window(key)[0] + timedelta(minutes=5)
    branch = publisher.branch_for(key)
    work = tmp_path / "next-package"
    git(root, "worktree", "add", "-b", branch, str(work), base)
    (work / "datos/reddit_temas_emergentes.csv").write_bytes(b"tema,menciones\nPython,800\n")
    write_source_package_receipt(work, now, now, now, list(REDDIT_SCOPE), 800)
    git(work, "add", "datos")
    git(work, "commit", "-m", "test: prepare next window")
    head = git(work, "rev-parse", "HEAD").decode().strip()
    git(root, "worktree", "remove", str(work))
    pr = None
    writes = []
    local_command = publisher.run_command

    def command(args, **kwargs):
        nonlocal pr
        if args[:2] == ("git", "ls-remote"):
            return local_command(args, **kwargs)
        if args[0] == "gh" and "GET" in args:
            return subprocess.CompletedProcess(args, 0, json.dumps([[pr] if pr else []]).encode(), b"")
        assert (state / f"{branch}.inflight").is_file()
        if args[0] == "git":
            writes.append("push")
            return local_command(args, **kwargs)
        assert "POST" in args
        writes.append("create")
        pr = {"number": 18, "state": "open", "auto_merge": None, "html_url": f"{publisher.ORIGIN}/pull/18",
              "head": {"ref": branch, "sha": head, "repo": {"full_name": publisher.REPOSITORY}},
              "base": {"ref": "main", "repo": {"full_name": publisher.REPOSITORY}}}
        return subprocess.CompletedProcess(args, 0, b"{}", b"")

    monkeypatch.setattr(publisher, "utc_now", lambda: now)
    monkeypatch.setattr(publisher, "run_command", command)
    assert publisher.run(root, key, base, head) == f"{publisher.ORIGIN}/pull/18"
    assert writes == ["push", "create"]
    assert old_marker.read_bytes() == b"previous-window-evidence"
    assert not (state / f"{branch}.inflight").exists()
    assert git(remote, "rev-parse", f"refs/heads/{branch}").decode().strip() == head


@pytest.mark.parametrize("failure", ["terminate", "query"])
@pytest.mark.parametrize("write", ["push", "post"])
def test_unknown_tree_termination_stops_reconciliation(delivery, monkeypatch, failure, write):
    import ctypes
    from scripts import reddit_publication_process as process

    if not hasattr(ctypes, "set_last_error"):
        pytest.skip("Windows API fixture")
    root, remote, base, branch, head, now, _ = delivery
    ref = f"refs/heads/{branch}"
    if write == "post":
        git(root, "push", "origin", f"{head}:{ref}")
    calls = []
    local_command = publisher.run_command

    class API:
        def TerminateJobObject(self, *_args):
            if failure == "terminate":
                ctypes.set_last_error(5)
                return False
            return True

        def QueryInformationJobObject(self, *_args):
            ctypes.set_last_error(5)
            return False

    def command(args, **kwargs):
        if args[:2] == ("git", "ls-remote"):
            return local_command(args, **kwargs)
        if args[0] == "gh" and "GET" in args:
            return subprocess.CompletedProcess(args, 0, b"[[]]", b"")
        calls.append("push" if args[0] == "git" else "post")
        process.stop_job(API(), 1)

    monkeypatch.setattr(publisher, "utc_now", lambda: now)
    monkeypatch.setattr(publisher, "run_command", command)
    with pytest.raises(RuntimeError, match="termination is UNKNOWN"):
        publisher.run(root, KEY, base, head)
    assert calls == [write]
    assert (root / "automation/state" / f"{branch}.json").is_file()
    assert publisher.clean_main(root) == base
    assert git(remote, "rev-parse", "refs/heads/main").decode().strip() == base
