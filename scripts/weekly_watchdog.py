"""One issue per week about the weekly refresh. Writes only issues; unreadable is never healthy."""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "backend")]

from quality.source_freshness import (DEFAULT_MAX_SOURCE_AGE_HOURS as MAX_AGE_HOURS,  # noqa: E402
                                      check_recovery_core_freshness, parse_recovery_utc)
from scripts.weekly_publication_policy import BRANCH_PREFIX, weekly_branch  # noqa: E402

REPOSITORY = "Sam-24-dev/Technology-trend-analysis-platform"
OWNER, PUBLISHER, BOT = "Sam-24-dev", "ttap-weekly-publisher[bot]", "github-actions[bot]"
PAGES = "https://sam-24-dev.github.io/Technology-trend-analysis-platform/assets/data/run_manifest.json"
MANIFEST = "frontend/assets/data/run_manifest.json"
MAX_AGE = timedelta(hours=MAX_AGE_HOURS)
EARLY_AFTER = timedelta(hours=22)  # Monday cron starts have been up to about 21 h late.
URGENT_WITHIN = timedelta(hours=16)  # Hourly schedules here have left gaps of over 10 h.
PAGES_GRACE, RUN_LIMIT, PUBLISH_GRACE = timedelta(hours=2), timedelta(hours=3), timedelta(minutes=15)
MAX_ITEMS, MAX_CANDIDATES = 1000, 5  # Listing size, and merged PRs read to find the last data PR.
NEWEST = "sort=created&direction=desc"
GUAYAQUIL = timezone(timedelta(hours=-5))  # Ecuador has no daylight saving time.
WEEK = re.compile(r"<!-- ttap-watchdog week=([0-9]{4}-[0-9]{2}-[0-9]{2}) -->")
NOTIFIED = re.compile(r"<!-- ttap-watchdog notified=([a-z0-9_: ]*) -->")


def when(moment):
    return f"{moment:%Y-%m-%d %H:%M} UTC ({moment.astimezone(GUAYAQUIL):%Y-%m-%d %H:%M} America/Guayaquil)"


def data_time(raw, now):
    """Oldest mandatory dataset time of a manifest, checked by the production freshness rule."""
    manifest = json.loads(raw)
    generated = parse_recovery_utc(manifest["generated_at_utc"])
    if generated > now + timedelta(minutes=5):
        raise ValueError("Manifest generated in the future")
    oldest = check_recovery_core_freshness(manifest["dataset_summaries"], clock=lambda: generated)
    return min(parse_recovery_utc(value) for value in oldest.values())


def get(api, path):
    return json.loads(api("GET", f"repos/{REPOSITORY}{path}"))


def require(ok, reason="Unreadable listing"):
    if not ok:
        raise ValueError(reason)


def listed(api, path, key=None):
    """Every item of a listing, or an error: a partial or malformed answer never proves that all is well.

    gh follows GitHub's rel="next" links, the documented sign of more pages. A short page proves nothing.
    """
    pages = json.loads(api("PAGES", f"repos/{REPOSITORY}{path}&per_page=100"))
    require(isinstance(pages, list) and pages)
    if key:
        require(all(isinstance(page, dict) and type(page.get("total_count")) is int for page in pages))
    batches = [page.get(key) for page in pages] if key else pages
    require(all(isinstance(batch, list) for batch in batches))
    items = [item for batch in batches for item in batch]
    require(all(isinstance(item, dict) and type(item.get("id")) is int for item in items))
    require(len(items) <= MAX_ITEMS, "Listing too long to verify")
    require(len({item["id"] for item in items}) == len(items), "Repeated items in a listing")
    require(not key or pages[-1]["total_count"] == len(items), "Incomplete listing")
    return items


def data_pr(api, number):
    """The pull request, only if it is a weekly data PR of the publisher into main."""
    pr = get(api, f"/pulls/{number}")
    ours = (pr["user"]["login"] == PUBLISHER and pr["base"]["ref"] == "main"
            and pr["head"]["ref"].startswith(BRANCH_PREFIX)
            and (pr["head"]["repo"] or {}).get("full_name") == REPOSITORY)
    return pr if ours else None


def publisher_prs(api, start):
    """Data PRs that matter now: open ones, this week's and the last merged one, however old."""
    rows = listed(api, f"/issues?state=all&creator=ttap-weekly-publisher%5Bbot%5D&{NEWEST}")
    for row in rows:
        link = row.get("pull_request")  # The publisher only opens pull requests.
        require(type(row.get("number")) is int and row.get("state") in ("open", "closed")
                and isinstance(row.get("created_at"), str)
                and isinstance(link, dict) and isinstance(link.get("merged_at", 0), (str, type(None))))
    merged = sorted((row for row in rows if row["pull_request"]["merged_at"]),
                    key=lambda row: row["pull_request"]["merged_at"], reverse=True)
    read = {}
    for row in merged[:MAX_CANDIDATES]:  # A newer merge may not be a data PR: look past it.
        read[row["number"]] = data_pr(api, row["number"])
        if read[row["number"]]:
            break
    else:
        require(len(merged) <= MAX_CANDIDATES, "The last merged data PR cannot be identified")
    for row in rows:
        if row["number"] not in read and (row["state"] == "open" or parse_recovery_utc(row["created_at"]) >= start):
            read[row["number"]] = data_pr(api, row["number"])
    return [pr for pr in read.values() if pr]


def manifest_at(api, ref):
    return base64.b64decode(get(api, f"/contents/{MANIFEST}?ref={ref}")["content"])


def write_issue(api, method, path, payload):
    if not re.fullmatch(r"/issues(/[0-9]+(/comments)?)?", path):
        raise ValueError("The watchdog only writes issues")
    return json.loads(api(method, f"repos/{REPOSITORY}{path}", payload))


def review(api, pr, week, main_sha, etl_active, now):
    name = f"data PR #{pr['number']}"
    blocks = "" if pr["head"]["ref"] == BRANCH_PREFIX + week else " It blocks this week's data: it cannot be published."
    raw = manifest_at(api, pr["head"]["sha"])
    try:
        expiry = data_time(raw, now) + MAX_AGE
    except (ValueError, KeyError, TypeError):
        return "urgent", "pr_unverifiable", f"The manifest of {name} cannot be validated.{blocks}"
    if expiry < now:
        return "critical", "pr_expired", f"Do not merge {name}: it expired {when(expiry)}. Close it.{blocks}"
    # The deploy only admits a data commit whose single parent is still the head of main.
    if [parent["sha"] for parent in get(api, f"/git/commits/{pr['head']['sha']}")["parents"]] != [main_sha]:
        return "urgent", "pr_not_deployable", f"Do not merge {name}: main moved, so it would not deploy.{blocks}"
    action = f"Review {name}" if etl_active else f"Enable the ETL workflow before merging {name}"
    return ("urgent" if expiry - now < URGENT_WITHIN else "early", "review_needed",
            f"{action}; squash-merge it well before {when(expiry)}, as the deploy rechecks freshness. "
            f"Do not use Update branch.{blocks}")


def extraction(api, current, start, now):
    if any(not pr["merged_at"] for pr in current):
        return [("early", "pr_closed", "This week's data PR was closed without merging.")]
    path = f"/actions/workflows/etl_semanal.yml/runs?branch=main&created=%3E%3D{start:%Y-%m-%dT%H:%M:%SZ}"
    runs = [run for run in listed(api, path, "workflow_runs")
            if run["event"] in ("schedule", "workflow_dispatch")  # Fork PRs list here too.
            and parse_recovery_utc(run["created_at"]) >= start]
    if not runs:
        late = now - start >= EARLY_AFTER
        return [("early", "etl_missing", "No extraction run this week. A manual run is your call.")] if late else []
    last = max(runs, key=lambda run: run["created_at"])
    stage = None
    if last["status"] != "completed":
        started = last.get("run_started_at") or last["created_at"]  # A re-run keeps its old created_at.
        if now - parse_recovery_utc(started) > RUN_LIMIT or now - start >= EARLY_AFTER:
            stage = "etl_delayed"
    elif last["conclusion"] != "success":
        stage = "etl_cancelled" if last["conclusion"] == "cancelled" else "etl_failed"
    elif now - parse_recovery_utc(last["updated_at"]) > PUBLISH_GRACE:
        stage = "publication_missing"
    return [("early", stage, f"Check extraction run {last['id']} before running again.")] if stage else []


def findings(api, pages, now):
    week = weekly_branch(f"{now:%Y-%m-%dT%H:%M:%SZ}").removeprefix(BRANCH_PREFIX)
    start, found, deploy = parse_recovery_utc(week + "T08:17:00Z"), [], None
    main_raw = manifest_at(api, "main")
    main_time = data_time(main_raw, now)
    try:
        served = pages()
        served_time = data_time(served, now)
    except (subprocess.SubprocessError, ValueError, KeyError, TypeError):
        served = served_time = None
        found.append(("urgent", "pages_unverifiable", "The served manifest cannot be read or validated."))
    expiry = (served_time or main_time) + MAX_AGE
    if expiry - now < URGENT_WITHIN:
        level, stage = ("critical", "data_expired") if expiry < now else ("urgent", "data_expiring")
        found.append((level, stage, f"Published data expiry: {when(expiry)}."))
    prs = publisher_prs(api, start)
    waiting = [pr for pr in prs if pr["state"] == "open"]
    current = [pr for pr in prs if pr["head"]["ref"] == BRANCH_PREFIX + week]
    etl_active = get(api, "/actions/workflows/etl_semanal.yml")["state"] == "active"
    if not etl_active:
        found.append(("urgent" if waiting else "early", "etl_disabled",
                      "The ETL workflow is disabled: no extraction, and a data PR would not deploy."))
    if waiting:
        main_sha = get(api, "/git/ref/heads/main")["object"]["sha"]
        found.extend(review(api, pr, week, main_sha, etl_active, now) for pr in waiting)
    behind = served is not None and served != main_raw
    last = max((pr for pr in prs if pr["merged_at"]), key=lambda pr: pr["merged_at"], default=None)
    if last:  # A failed deploy stays reported until it succeeds or a newer data PR is merged.
        path = f"/actions/workflows/deploy_frontend.yml/runs?head_sha={last['head']['sha']}"
        runs = [run for run in listed(api, path, "workflow_runs") if run["conclusion"] != "skipped"]
        deploy = max(runs, key=lambda run: run["created_at"], default=None)
        if deploy and deploy["status"] == "completed" and deploy["conclusion"] != "success":
            found.append(("urgent", "deploy_failed", f"Deploy Frontend failed for data PR #{last['number']}."))
    if behind and (not last or now - parse_recovery_utc(last["merged_at"]) > PAGES_GRACE):
        found.append(("urgent", "pages_stale", "The served manifest differs from the one on main."))
    # Only this week's open PR stands for this week's extraction; an older one says nothing about it.
    if main_time < start and not any(pr["state"] == "open" for pr in current):
        found.extend(extraction(api, current, start, now))
    # Closing needs proof: a visible last data PR whose deploy succeeded.
    verified = deploy is not None and deploy["conclusion"] == "success"
    return week, found, served_time, served == main_raw and verified


def weekly_issues(api):
    issues = {}
    for issue in listed(api, f"/issues?state=all&creator=github-actions%5Bbot%5D&{NEWEST}"):
        match = WEEK.search(issue.get("body") or "")
        if match and "pull_request" not in issue and issue["user"]["login"] == BOT:
            issues[match[1]] = issue  # newest first, so the oldest one wins
    return issues


def marked(body, keys):
    line = f"<!-- ttap-watchdog notified={' '.join(sorted(keys))} -->"
    return NOTIFIED.sub(line, body) if NOTIFIED.search(body) else f"{body}\n{line}"  # restored if edited away


def alert(api, issue, week, found, served_time, now):
    # A message is announced once. Another PR, run or date makes it a new one.
    keys = {f"{level}:{stage}:{hashlib.sha256(detail.encode()).hexdigest()[:8]}" for level, stage, detail in found}
    ordered = sorted(found, key=lambda item: ("critical", "urgent", "early").index(item[0]))
    served = f"extracted {when(served_time)}, expires {when(served_time + MAX_AGE)}" if served_time else "unknown"
    lines = [f"- **{level.upper()}** `{stage}`: {detail}" for level, stage, detail in ordered]
    text = "\n".join([f"@{OWNER} the weekly refresh needs attention.", "", *lines, "",
                      f"Served data: {served}.", f"Checked {when(now)}."])
    if not issue:
        body = f"{text}\n<!-- ttap-watchdog week={week} -->"
        write_issue(api, "POST", "/issues", {"title": f"Weekly data refresh {week} needs attention",
                    "labels": ["watchdog"], "assignees": [OWNER], "body": marked(body, keys)})
        return
    seen = set((NOTIFIED.search(issue["body"]) or ["", ""])[1].split())
    if keys - seen:
        # Comment first: if recording it fails, the next run repeats rather than loses it.
        path = f"/issues/{issue['number']}"
        write_issue(api, "POST", f"{path}/comments", {"body": text})
        write_issue(api, "PATCH", path, {"state": "open", "body": marked(issue["body"], seen | keys)})


def check(api, pages, now):
    week, found, served_time, matches_main = findings(api, pages, now)
    issues = weekly_issues(api)
    if found:
        alert(api, issues.get(week), week, found, served_time, now)
    elif matches_main:
        # Close issues whose week the served data covers. A new week alone never does.
        for issue_week, issue in issues.items():
            if issue["state"] == "open" and served_time >= parse_recovery_utc(issue_week + "T08:17:00Z"):
                path = f"/issues/{issue['number']}"
                note = f"Resolved: served data is current and matches main. Checked {when(now)}."
                write_issue(api, "POST", f"{path}/comments", {"body": note})
                closed = {"state": "closed", "state_reason": "completed", "body": marked(issue["body"], ())}
                write_issue(api, "PATCH", path, closed)
    return [f"{level}:{stage}" for level, stage, _ in found]


def output(command, data=None):
    return subprocess.run(command, input=data, stdout=subprocess.PIPE, timeout=120, check=True).stdout


def gh_api(method, path, payload=None):
    """PAGES is a GET of a whole listing, returned as one JSON array of pages."""
    paged = ["--paginate", "--slurp"] if method == "PAGES" else []
    command = ["gh", "api", "--method", "GET" if paged else method, path, *paged]
    command += ["--input", "-"] if payload else []
    return output(command, json.dumps(payload).encode() if payload else None)


def served_manifest():
    curl = ["curl", "--fail", "--silent", "--show-error", "--retry", "2", "--max-time", "30"]
    return output(curl + [f"{PAGES}?t={int(time.time())}"])


def main(now=None):
    now = now or datetime.now(timezone.utc)
    found = check(gh_api, served_manifest, now)
    line = f"Watchdog {when(now)}: {', '.join(found) or 'nothing to report'}"
    print(line)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write(line + "\n")


if __name__ == "__main__":
    main()
