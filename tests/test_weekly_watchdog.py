import base64
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from itertools import count
from pathlib import Path

import pytest

from quality.source_freshness import REQUIRED_SOURCE_DATASETS
from scripts import weekly_watchdog as wd

W = datetime(2027, 1, 4, 8, 17, tzinfo=timezone.utc)
NAMES = REQUIRED_SOURCE_DATASETS["github"] + REQUIRED_SOURCE_DATASETS["stackoverflow"]


def at(hours):
    return W + timedelta(hours=hours)


def iso(hours_or_moment):
    moment = at(hours_or_moment) if isinstance(hours_or_moment, (int, float)) else hours_or_moment
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def manifest(moment, older=None, names=NAMES):
    rows = [{"dataset": name, "updated_at_utc": iso(moment)} for name in names]
    if older:
        rows[-1]["updated_at_utc"] = iso(older)
    return json.dumps({"generated_at_utc": iso(moment), "degraded_mode": True, "dataset_summaries": rows}).encode()


OLD = manifest(at(-152))  # last cycle's data: it expires at W+40h
NEW = manifest(at(1))


def pr(state="open", merged=None, author=wd.PUBLISHER, repo=wd.REPOSITORY, week="2027-01-04", number=160):
    head = {"ref": f"data/weekly-recovery-{week}", "sha": "a" * 40, "repo": {"full_name": repo}}
    return {"number": number, "state": state, "merged_at": merged and iso(merged), "user": {"login": author},
            "created_at": f"{week}T09:00:00Z", "merge_commit_sha": "b" * 40, "base": {"ref": "main"}, "head": head}


RUN_IDS = count(1)


def run(conclusion="success", created=1, status="completed", updated=None):
    return {"id": next(RUN_IDS), "event": "schedule", "status": status, "conclusion": conclusion,
            "created_at": iso(created), "updated_at": iso(created if updated is None else updated)}


def paged(rows, size=100):
    return [rows[first:first + size] for first in range(0, len(rows), size)] or [[]]


class Fake:
    def __init__(self, served=OLD, main=OLD, etl="active", runs=(), prs=(), deploys=(), candidate=NEW):
        self.served, self.main, self.candidate, self.etl = served, main, candidate, etl
        self.runs, self.prs, self.deploys = list(runs), list(prs), list(deploys)
        self.issues, self.writes, self.broken, self.lost = [], [], False, False
        self.parent, self.gets = "c" * 40, []

    def pages(self):
        if self.served is None:
            raise subprocess.CalledProcessError(22, "curl")
        return self.served

    def api(self, method, path, payload=None):
        if self.broken:
            raise OSError("GitHub unavailable")
        path = path.removeprefix(f"repos/{wd.REPOSITORY}")
        if method not in ("GET", "PAGES"):
            return json.dumps(self.write(method, path, payload)).encode()
        assert (method == "PAGES") == path.endswith("&per_page=100"), "listings are read whole, the rest once"
        if path.startswith("/contents/"):
            raw = self.main if path.endswith("ref=main") else self.candidate
            return json.dumps({"content": base64.b64encode(raw).decode()}).encode()
        return json.dumps(self.read(path)).encode()

    def read(self, path):
        """Answer exactly the queries the watchdog must send; a listing comes as its pages."""
        self.gets.append(path)
        flows = "/actions/workflows"
        if path == f"{flows}/etl_semanal.yml":
            return {"state": self.etl}
        if path == "/git/ref/heads/main":
            return {"object": {"sha": "c" * 40}}
        if path == f"/git/commits/{'a' * 40}":
            return {"parents": [{"sha": self.parent}]}
        if path.startswith("/pulls/"):
            return next(found for found in self.prs if path == f"/pulls/{found['number']}")
        query = path.removesuffix("&per_page=100")
        author, newest = "/issues?state=all&creator=", "&sort=created&direction=desc"
        lists = {f"{author}ttap-weekly-publisher%5Bbot%5D{newest}": [
                     {"id": found["number"], "number": found["number"], "state": found["state"],
                      "created_at": found["created_at"], "pull_request": {"merged_at": found["merged_at"]}}
                     for found in self.prs],
                 f"{author}github-actions%5Bbot%5D{newest}": self.issues[::-1]}
        keyed = {re.escape(f"{flows}/etl_semanal.yml/runs?branch=main&created=%3E%3D") + r"[0-9T:-]+Z": self.runs,
                 re.escape(f"{flows}/deploy_frontend.yml/runs?head_sha={'a' * 40}"): self.deploys}
        if query in lists:
            return paged(lists[query])
        rows = next(rows for pattern, rows in keyed.items() if re.fullmatch(pattern, query))
        return [{"total_count": len(rows), "workflow_runs": batch} for batch in paged(rows)]

    def write(self, method, path, payload):
        self.writes.append((method, path, payload))
        if path == "/issues":
            self.add(payload["body"])
            if self.lost:
                raise OSError("response lost after the write")
            return self.issues[-1]
        issue = self.issues[int(path.split("/")[2]) - 1]
        if not path.endswith("/comments"):
            issue.update(payload)
        return issue

    def add(self, body, author=wd.BOT):
        number = len(self.issues) + 1
        self.issues.append({"id": number, "number": number, "state": "open", "body": body, "user": {"login": author}})

    def check(self, hours):
        self.writes = []
        return wd.check(self.api, self.pages, at(hours))


FRESH = {"served": NEW, "main": NEW}
MERGED = {"main": NEW, "prs": [pr("closed", merged=at(-163), week="2026-12-28", number=150),
                               pr("closed", merged=at(5))]}
FAILED = {"deploys": [run("failure", 5)]}
AGING = manifest(at(-152), older=at(-160))  # one dataset older than the rest expires first
LEFT_OVER = {"prs": [pr(week="2026-12-28")], "candidate": manifest(at(-152))}


@pytest.mark.parametrize("hours, state, expected", [
    (30, FRESH, ""),
    (23, {}, "early:etl_missing"),
    (25, {}, "early:etl_missing urgent:data_expiring"),
    (41, {}, "early:etl_missing critical:data_expired"),
    (23, {"runs": [run(created=-100), {**run("failure"), "event": "pull_request"}]}, "early:etl_missing"),
    (20, {"served": AGING, "main": AGING}, "urgent:data_expiring"),
    (1, {"etl": "disabled_manually"}, "early:etl_disabled"),
    (2, {"etl": "disabled_manually", "prs": [pr()]}, "urgent:etl_disabled early:review_needed"),
    (2, {"runs": [run(created=0.5), run("failure")]}, "early:etl_failed"),
    (2, {"runs": [run("cancelled")]}, "early:etl_cancelled"),
    (2, {"runs": [run(None, status="in_progress")]}, ""),
    (5, {"runs": [run(None, status="queued")]}, "early:etl_delayed"),
    (5, {"runs": [{**run(None, status="in_progress"), "run_started_at": iso(4.5)}]}, ""),
    (23, {"runs": [run(None, created=22.5, status="in_progress")]}, "early:etl_delayed"),
    (1.1, {"runs": [run(updated=1)]}, ""),
    (2, {"runs": [run(updated=1)]}, "early:publication_missing"),
    (2, {**FRESH, "prs": [pr(week="2026-12-28")], "candidate": manifest(at(-178))}, "urgent:review_needed"),
    (2, {**FRESH, "prs": [pr()], "candidate": manifest(at(-191))}, "critical:pr_expired"),
    (2, {**FRESH, "prs": [pr()], "candidate": b"{}"}, "urgent:pr_unverifiable"),
    (2, {"prs": [pr("closed")]}, "early:pr_closed"),
    (23, {"prs": [pr(author="someone"), pr(repo="fork/repo", number=161),
                  {**pr(number=162), "base": {"ref": "release"}}]}, "early:etl_missing"),
    (6, MERGED, ""),
    (8, MERGED, "urgent:pages_stale"),
    (41, MERGED, "urgent:pages_stale critical:data_expired"),
    (6, {**MERGED, **FAILED}, "urgent:deploy_failed"),
    (6, {**FRESH, "prs": MERGED["prs"], "deploys": [run("failure", 4), run(created=5), run("skipped", 5.5)]}, ""),
    (170, {**FRESH, "prs": MERGED["prs"], **FAILED}, "urgent:deploy_failed"),
    (2, {**FRESH, "served": None}, "urgent:pages_unverifiable"),
    (2, {**FRESH, "served": manifest(at(1), names=NAMES[1:])}, "urgent:pages_unverifiable"),
    (2, {**FRESH, "served": manifest(at(3))}, "urgent:pages_unverifiable"),
    # A data PR left over from an earlier week never hides what happens to this week's extraction.
    (23, {**LEFT_OVER}, "early:review_needed early:etl_missing"),
    (23, {**LEFT_OVER, "runs": [run("failure")]}, "early:review_needed early:etl_failed"),
    (23, {**LEFT_OVER, "runs": [run()]}, "early:review_needed early:publication_missing"),
    (5, {"runs": [{**run(None, status="queued"), "run_started_at": None}]}, "early:etl_delayed"),
    # Production accepts data aged exactly 192 h, so it is not expired yet.
    (40, {}, "early:etl_missing urgent:data_expiring"),
    (2, {**FRESH, "prs": [pr()], "candidate": manifest(at(-190))}, "urgent:review_needed"),
])
def test_each_state_reports_exactly_its_stages(hours, state, expected):
    fake = Fake(**state)
    assert sorted(fake.check(hours)) == sorted(expected.split())
    assert len(fake.writes) == (1 if expected else 0)


def test_one_issue_per_week_notifies_each_change_once():
    fake = Fake(runs=[run("failure")])
    fake.check(2)
    (method, path, issue), = fake.writes
    assert (method, path) == ("POST", "/issues") and issue["assignees"] == ["Sam-24-dev"]
    assert "@Sam-24-dev" in issue["body"] and "week=2027-01-04" in issue["body"]
    assert "2027-01-06 00:17 UTC (2027-01-05 19:17 America/Guayaquil)" in issue["body"]
    fake.check(3)
    assert fake.writes == []
    fake.check(25)  # escalation
    assert [w[1] for w in fake.writes] == ["/issues/1/comments", "/issues/1"] and "@Sam-24-dev" in str(fake.writes)
    fake.check(26)
    assert fake.writes == []
    for served, etl in ((None, "active"), (OLD, "disabled_manually"), (None, "active")):
        fake.served, fake.etl = served, etl
        fake.check(26)
    assert fake.writes == []  # a condition that comes back is not announced twice
    fake.served = OLD
    fake.issues[0]["state"] = "closed"  # closed by the owner: stays so until something new
    fake.check(27)
    assert fake.writes == []
    fake.check(41)
    assert fake.issues[0]["state"] == "open" and len(fake.issues) == 1


def test_resolved_only_after_verified_publication_and_reopens_on_recurrence_or_keeps_older_weeks():
    fake = Fake(runs=[run("failure")])
    fake.check(2)
    fake.runs, fake.prs = [], [pr("closed", merged=at(-150), week="2026-12-28")]
    fake.deploys = [run("success", -150)]  # last week's publication is verified, this week's is not there
    assert fake.check(3) == [] and fake.writes == []  # nothing wrong, but nothing published yet
    fake.served, fake.main, fake.prs = NEW, manifest(at(5)), [pr("closed", merged=at(5))]
    assert fake.check(6) == [] and fake.writes == []  # Pages still behind main
    fake.main, fake.deploys, fake.etl = NEW, [run("success", 5)], "disabled_manually"
    fake.check(4)
    assert fake.issues[0]["state"] == "open"
    fake.etl = "active"
    fake.check(5)
    assert len(fake.writes) == 2 and fake.issues[0]["state"] == "closed"
    fake.check(6)
    assert fake.writes == []
    fake.etl = "disabled_manually"
    fake.check(7)
    assert fake.issues[0]["state"] == "open" and len(fake.issues) == 1
    fake.etl, fake.served, fake.main = "active", OLD, OLD
    fake.check(170)  # next week with nothing published: a new week never closes an issue
    assert [issue["state"] for issue in fake.issues] == ["open", "open"]
    fake.served = fake.main = manifest(at(171))
    fake.check(172)
    assert [issue["state"] for issue in fake.issues] == ["closed", "closed"]


def test_issues_from_others_are_ignored_and_a_lost_response_creates_no_second_one():
    fake = Fake(runs=[run("failure")])
    fake.add("<!-- ttap-watchdog week=2027-01-04 -->\n<!-- ttap-watchdog notified=early:etl_failed -->", "intruder")
    fake.lost = True
    with pytest.raises(OSError):
        fake.check(2)
    fake.lost = False
    fake.check(3)
    assert fake.writes == [] and len(fake.issues) == 2
    fake.add(fake.issues[1]["body"])  # a duplicate: the oldest issue of the week keeps the record
    assert fake.check(25) and fake.writes[-1][1] == "/issues/2"


def test_main_drives_the_real_commands(monkeypatch, tmp_path):
    fake = Fake(runs=[run("failure")])

    def command(args, input=None, **_):
        if args[0] == "curl":
            assert args[-1].startswith(wd.PAGES + "?t=")
            return subprocess.CompletedProcess(args, 0, fake.served)
        assert args[:3] == ["gh", "api", "--method"] and ("--slurp" in args) is ("--paginate" in args)
        method = "PAGES" if "--paginate" in args else args[3]
        assert args[3] == ("GET" if method == "PAGES" else method)  # gh is never told a method of ours
        return subprocess.CompletedProcess(args, 0, fake.api(method, args[4], json.loads(input) if input else None))

    monkeypatch.setattr(wd.subprocess, "run", command)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    wd.main(at(2))
    assert len(fake.issues) == 1 and "early:etl_failed" in (tmp_path / "summary").read_text(encoding="utf-8")


def test_the_watchdog_can_only_write_issues():
    for path in ("/pulls/1/merge", "/actions/workflows/etl_semanal.yml/dispatches", "/git/refs", "/contents/x"):
        with pytest.raises(ValueError):
            wd.write_issue(lambda *_: pytest.fail("request sent"), "POST", path, {})
    script = Path(wd.__file__).read_text(encoding="utf-8")
    assert not re.search(r"dispatches|/merge\b|access_tokens|secrets", script) and script.count("subprocess.run") == 1
    root = Path(wd.__file__).resolve().parents[1]
    text = (root / ".github/workflows/weekly_watchdog.yml").read_text(encoding="utf-8")
    permissions = re.search(r"(?m)^permissions:\n((?:  .*\n)+)", text)[1].split()
    assert " ".join(permissions) == "contents: read actions: read pull-requests: read issues: write"
    assert len(re.findall(r"\bpermissions\b", text)) == 1
    assert not re.search(r"secrets|environment:|artifact|github\.event\.|continue-on-error|ref:", text)
    assert len(re.findall(r"uses: [^@\s]+@[0-9a-f]{40}\b", text)) == text.count("uses:") == 2
    assert "persist-credentials: false" in text and "group: weekly-watchdog\n  cancel-in-progress: false" in text
    assert re.findall(r"(?m)^ +run: (.*)$", text) == ["python -m scripts.weekly_watchdog"]
    gate = "if: ${{ github.ref == 'refs/heads/main' && vars.TTAP_WATCHDOG_ENABLED == 'true' }}\n"
    assert re.findall(r"(?m)^ +(if: .*\n)", text) == [gate] and "inputs" not in text
    assert "workflows: [ETL Weekly Data Refresh, Deploy Frontend]" in text


def unmerged(total):
    """Data PRs of an earlier week, newer in the listing than the one that matters."""
    return [pr("closed", week="2026-12-28", number=1000 + index) for index in range(total)]


def with_open_issue(fake):
    fake.add("<!-- ttap-watchdog week=2027-01-04 -->")
    return fake


@pytest.mark.parametrize("newer", [49, 50, 99, 100, 250])
def test_a_failed_deploy_behind_newer_pull_requests_is_never_reported_as_resolved(newer):
    data = pr("closed", merged=at(5))
    fake = with_open_issue(Fake(**FRESH, prs=unmerged(newer) + [data, MERGED["prs"][0]], deploys=FAILED["deploys"]))
    assert fake.check(6) == ["urgent:deploy_failed"] and fake.issues[0]["state"] == "open"
    assert [path for path in fake.gets if path.startswith("/pulls/")] == ["/pulls/160"]


def test_the_newest_run_and_the_week_issue_are_found_past_the_first_page():
    fake = Fake(**MERGED | FRESH, deploys=[run("skipped") for _ in range(100)] + FAILED["deploys"])
    assert fake.check(6) == ["urgent:deploy_failed"]
    fake = Fake(runs=[run(created=0.5) for _ in range(100)] + [run("failure")])
    assert fake.check(2) == ["early:etl_failed"]
    fake = Fake(runs=[run("failure")])
    fake.check(2)
    for _ in range(100):
        fake.add("an unrelated automated issue")
    assert fake.check(2) == ["early:etl_failed"] and fake.writes == []
    fake.runs, fake.served, fake.main = [], NEW, NEW
    fake.prs, fake.deploys = [pr("closed", merged=at(1))], [run("success", 1)]
    fake.check(3)
    assert fake.issues[0]["state"] == "closed"


def closed_rows(first, total=100):
    return [{"id": number, "number": number, "state": "closed", "pull_request": {"merged_at": None},
             "created_at": iso(-100)} for number in range(first, first + total)]


def gh_fails():
    raise subprocess.CalledProcessError(1, "gh")


def answering(fragment, answer):
    """A fault: every listing whose path holds the fragment gets this answer instead."""
    def apply(fake):
        original = fake.read
        fake.read = lambda path: answer() if fragment in path else original(path)
    return apply


@pytest.mark.parametrize("fault, error, reason", [
    (lambda fake: setattr(fake, "broken", True), OSError, "unavailable"),
    (lambda fake: setattr(fake, "main", b"{}"), KeyError, "generated_at_utc"),
    (lambda fake: setattr(fake, "main", b"<html>"), ValueError, "Expecting value"),
    (answering("ttap-weekly-publisher", gh_fails), subprocess.CalledProcessError, "gh"),
    (answering("ttap-weekly-publisher", lambda: [closed_rows(0), closed_rows(0, 50)]), ValueError, "Repeated"),
    (answering("ttap-weekly-publisher", lambda: paged(closed_rows(0, 1001))), ValueError, "too long"),
    (answering("deploy_frontend", lambda: [{"total_count": 2, "workflow_runs": []}]), ValueError, "Incomplete"),
    (answering("deploy_frontend", lambda: {}), ValueError, "Unreadable"),
    (answering("deploy_frontend", lambda: [{"workflow_runs": []}]), ValueError, "Unreadable"),
    (answering("deploy_frontend", lambda: [{"total_count": 0, "workflow_runs": {}}]), ValueError, "Unreadable"),
    (answering("deploy_frontend", lambda: [{"total_count": 1, "workflow_runs": ["run"]}]), ValueError, "Unreadable"),
])
def test_anything_unreadable_or_incomplete_fails_the_job_and_writes_nothing(fault, error, reason):
    fake = with_open_issue(Fake(**FRESH, prs=[pr("closed", merged=at(5))], deploys=[run("success", 5)]))
    fault(fake)
    with pytest.raises(error, match=reason):
        fake.check(6)
    assert fake.writes == []


@pytest.mark.parametrize("pages, count", [
    (paged(closed_rows(0, 999)), 999),
    (paged(closed_rows(0, 1000)), 1000),
    (paged(closed_rows(0, 90), 30), 90),  # pages shorter than asked for, followed by more
    ([[]], 0),
])
def test_a_listing_of_up_to_a_thousand_items_is_read_whole(pages, count):
    assert len(wd.listed(lambda *_: json.dumps(pages).encode(), "/issues?state=all")) == count


@pytest.mark.parametrize("row", [
    {"state": "merged"}, {"number": "160"}, {"created_at": None}, {"pull_request": None},
    {"pull_request": {}}, {"pull_request": {"merged_at": 0}},
])
def test_a_publisher_row_that_cannot_be_read_is_an_error_not_a_missing_pr(row):
    fake = with_open_issue(Fake(**FRESH))
    answering("ttap-weekly-publisher", lambda: [[{**closed_rows(1, 1)[0], **row}]])(fake)
    with pytest.raises(ValueError, match="Unreadable"):
        fake.check(6)
    assert fake.writes == []


@pytest.mark.parametrize("others, found", [(4, True), (5, False)])
def test_the_search_for_the_last_data_pr_is_bounded_and_fails_loudly(others, found):
    data = pr("closed", merged=at(-140), week="2026-12-28", number=150)
    newer = [{**pr("closed", merged=at(-10 - n), week="2026-12-28", number=151 + n), "base": {"ref": "release"}}
             for n in range(others)]
    fake = Fake(prs=[data, *newer], deploys=[run("failure", -140)])
    if found:
        assert "urgent:deploy_failed" in fake.check(3)
    else:
        with pytest.raises(ValueError, match="cannot be identified"):
            fake.check(3)
    assert sum(path.startswith("/pulls/") for path in fake.gets) == 5


@pytest.mark.parametrize("week, blocks", [("2027-01-04", False), ("2026-12-28", True)])
def test_merging_is_recommended_only_while_the_data_pr_would_still_deploy(week, blocks):
    for parent, stage in (("c" * 40, "review_needed"), ("d" * 40, "pr_not_deployable")):
        fake = Fake(prs=[pr(week=week)], runs=[run()], candidate=manifest(at(-152)))
        fake.parent = parent
        assert any(found.endswith(stage) for found in fake.check(2))
        body = fake.writes[0][2]["body"]
        assert ("squash-merge it well before" in body) is (stage == "review_needed")
        assert ("Do not merge data PR #160" in body) is (stage == "pr_not_deployable")
        assert ("cannot be published" in body) is blocks


def test_a_merged_data_pr_without_a_successful_deploy_keeps_the_issue_open():
    fake = with_open_issue(Fake(**FRESH, prs=[pr("closed", merged=at(5))]))
    for deploys in ([], [run("skipped", 5)], [run(None, 5, "queued")]):
        fake.deploys = deploys
        assert fake.check(6) == [] and fake.writes == []
    fake.deploys = [run("success", 5)]
    fake.check(6)
    assert fake.issues[0]["state"] == "closed"


@pytest.mark.parametrize("first, second, stage", [
    (pr(week="2026-12-28", number=150), pr(number=161), "review_needed"),
    (pr("closed", merged=at(1)), pr("closed", merged=at(5), number=170), "deploy_failed"),
])
def test_the_same_stage_on_another_data_pr_is_announced_again(first, second, stage):
    fake = Fake(**FRESH, prs=[first], deploys=FAILED["deploys"])
    fake.check(6)
    fake.prs = [second]
    assert any(found.endswith(stage) for found in fake.check(7))
    assert f"#{second['number']}" in fake.writes[0][2]["body"] and fake.writes[0][1] == "/issues/1/comments"
    fake.check(8)
    assert fake.writes == []


def test_merging_is_not_recommended_while_a_disabled_etl_would_block_the_deploy():
    fake = Fake(etl="disabled_manually", prs=[pr()])
    fake.check(2)
    assert "Enable the ETL workflow before merging data PR #160" in fake.writes[0][2]["body"]


def test_a_hand_edited_issue_without_its_record_is_not_commented_on_every_run():
    fake = Fake(runs=[run("failure")])
    fake.add("<!-- ttap-watchdog week=2027-01-04 -->")
    fake.check(2)
    assert fake.writes
    fake.check(3)
    assert fake.writes == []


@pytest.mark.parametrize("answer", [{}, "", None, {"message": "error"}, [None], [{}], [{"id": "7"}], [{"id": 7}]])
def test_a_malformed_publisher_listing_never_reads_as_an_empty_inventory(answer):
    fake = Fake(**FRESH, prs=[pr("closed", merged=at(5))], deploys=FAILED["deploys"])
    fake.check(6)
    original = fake.read
    fake.read = lambda path: answer if "ttap-weekly-publisher" in path else original(path)
    with pytest.raises(ValueError):
        fake.check(7)
    assert fake.writes == [] and fake.issues[0]["state"] == "open"


@pytest.mark.parametrize("ineligible", [
    {"base": {"ref": "release"}},
    {"head": {"ref": "docs/other", "sha": "d" * 40, "repo": {"full_name": wd.REPOSITORY}}},
    {"head": {"ref": "data/weekly-recovery-2026-12-28", "sha": "d" * 40, "repo": {"full_name": "fork/repo"}}},
    {"user": {"login": "someone"}},
])
def test_a_newer_merge_that_is_not_a_data_pr_does_not_hide_the_one_that_is(ineligible):
    data = pr("closed", merged=at(-140), week="2026-12-28", number=150)
    newer = {**pr("closed", merged=at(-10), week="2026-12-28", number=151), **ineligible}
    fake = Fake(prs=[data, newer], deploys=[run("failure", -140)])
    assert "urgent:deploy_failed" in fake.check(3)


def test_an_issue_never_closes_without_a_visible_data_pr_and_its_deploy():
    fake = with_open_issue(Fake(**FRESH))
    assert fake.check(6) == [] and fake.writes == []
