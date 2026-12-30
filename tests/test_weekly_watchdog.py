import base64
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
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


def pr(state="open", merged=None, author=wd.PUBLISHER, repo=wd.REPOSITORY, week="2027-01-04"):
    head = {"ref": f"data/weekly-recovery-{week}", "sha": "a" * 40, "repo": {"full_name": repo}}
    return {"number": 160, "state": state, "merged_at": merged and iso(merged), "user": {"login": author}, "head": head}


def run(conclusion="success", created=1, status="completed", updated=None):
    return {"id": 7, "event": "schedule", "status": status, "conclusion": conclusion,
            "created_at": iso(created), "updated_at": iso(created if updated is None else updated)}


class Fake:
    def __init__(self, served=OLD, main=OLD, etl="active", runs=(), prs=(), deploys=(), candidate=NEW):
        self.served, self.main, self.candidate, self.etl = served, main, candidate, etl
        self.runs, self.prs, self.deploys = list(runs), list(prs), list(deploys)
        self.issues, self.writes, self.broken, self.lost = [], [], False, False

    def pages(self):
        if self.served is None:
            raise subprocess.CalledProcessError(22, "curl")
        return self.served

    def api(self, method, path, payload=None):
        if self.broken:
            raise OSError("GitHub unavailable")
        path = path.removeprefix(f"repos/{wd.REPOSITORY}")
        if method != "GET":
            return json.dumps(self.write(method, path, payload)).encode()
        if path.startswith("/contents/"):
            raw = self.main if path.endswith("ref=main") else self.candidate
            return json.dumps({"content": base64.b64encode(raw).decode()}).encode()
        flows, newest = "/actions/workflows", "&sort=created&direction=desc&per_page="
        routes = {f"{flows}/etl_semanal.yml/runs?branch=main&per_page=30": {"workflow_runs": self.runs},
                  f"{flows}/etl_semanal.yml": {"state": self.etl},
                  f"{flows}/deploy_frontend.yml/runs?head_sha={'a' * 40}&per_page=20": {"workflow_runs": self.deploys},
                  f"/pulls?state=all&base=main{newest}50": self.prs,
                  f"/issues?state=all&creator=github-actions%5Bbot%5D{newest}100": self.issues[::-1]}
        return json.dumps(routes[path]).encode()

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
        self.issues.append({"number": len(self.issues) + 1, "state": "open", "body": body, "user": {"login": author}})

    def check(self, hours):
        self.writes = []
        return wd.check(self.api, self.pages, at(hours))


FRESH = {"served": NEW, "main": NEW}
MERGED = {"main": NEW, "prs": [pr("closed", merged=at(-163), week="2026-12-28"), pr("closed", merged=at(5))]}
FAILED = {"deploys": [run("failure", 5)]}
AGING = manifest(at(-152), older=at(-160))  # one dataset older than the rest expires first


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
    (2, {"prs": [pr()], "runs": [run()]}, "early:review_needed"),
    (2, {**FRESH, "prs": [pr(week="2026-12-28")], "candidate": manifest(at(-178))}, "urgent:review_needed"),
    (2, {**FRESH, "prs": [pr()], "candidate": manifest(at(-191))}, "critical:pr_expired"),
    (2, {**FRESH, "prs": [pr()], "candidate": b"{}"}, "urgent:pr_unverifiable"),
    (2, {"prs": [pr("closed")]}, "early:pr_closed"),
    (23, {"prs": [pr(author="someone"), pr(repo="fork/repo")]}, "early:etl_missing"),
    (6, MERGED, ""),
    (8, MERGED, "urgent:pages_stale"),
    (41, MERGED, "urgent:pages_stale critical:data_expired"),
    (6, {**MERGED, **FAILED}, "urgent:deploy_failed"),
    (6, {**FRESH, "prs": MERGED["prs"], "deploys": [run("failure", 4), run(created=5), run("skipped", 5.5)]}, ""),
    (170, {**FRESH, "prs": MERGED["prs"], **FAILED}, "urgent:deploy_failed"),
    (6, {**FRESH, "prs": [pr("closed", merged=at(5))], **FAILED}, "urgent:deploy_failed"),
    (2, {**FRESH, "served": None}, "urgent:pages_unverifiable"),
    (2, {**FRESH, "served": manifest(at(1), names=NAMES[1:])}, "urgent:pages_unverifiable"),
    (2, {**FRESH, "served": manifest(at(3))}, "urgent:pages_unverifiable"),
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
    fake.runs = []
    assert fake.check(3) == [] and fake.writes == []  # nothing wrong, but nothing published yet
    fake.served, fake.main, fake.prs = NEW, manifest(at(5)), [pr("closed", merged=at(5))]
    assert fake.check(6) == [] and fake.writes == []  # Pages still behind main
    fake.main, fake.deploys = NEW, [run(None, 5, "in_progress")]
    assert fake.check(6) == [] and fake.writes == []  # served, but the deploy is still verifying
    fake.prs, fake.deploys, fake.etl = [], [], "disabled_manually"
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


@pytest.mark.parametrize("broken, error", [({"broken": True}, OSError), ({"main": b"{}"}, KeyError),
                                           ({"main": b"<html>"}, ValueError)])
def test_unreadable_signals_fail_the_job_and_write_nothing(broken, error):
    fake = Fake(**FRESH)
    vars(fake).update(broken)
    with pytest.raises(error):
        fake.check(2)
    assert fake.writes == []


def test_main_drives_the_real_commands(monkeypatch, tmp_path):
    fake = Fake(runs=[run("failure")])

    def command(args, input=None, **_):
        if args[0] == "curl":
            assert args[-1].startswith(wd.PAGES + "?t=")
            return subprocess.CompletedProcess(args, 0, fake.served)
        assert args[:3] == ["gh", "api", "--method"]
        return subprocess.CompletedProcess(args, 0, fake.api(args[3], args[4], json.loads(input) if input else None))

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
