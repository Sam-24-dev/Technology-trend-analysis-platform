"""Execute the actual pre-checkout resolver with authenticated transport fixtures."""

import copy
import http.client
import json
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = "Sam-24-dev/Technology-trend-analysis-platform"
BASE, HEAD, MERGE = (letter * 40 for letter in "abc")
CASES = [(action, defect) for action in ("opened", "synchronize", "reopened", "closed")
         for defect in (None, "fork", "stale_head", "main_advanced", "repository", "default_branch", "action", "sha", "redirect")]
CASES += [("closed", defect) for defect in ("parent", "merge", "authorizer", "merge_shape", "payload_base")]
CASES += [("closed", "original_base")]


@pytest.mark.parametrize("action,defect", CASES)
def test_trusted_checkout_precedes_any_repository_execution(tmp_path, monkeypatch, action, defect):
    merged = action == "closed"
    name = "deploy_frontend.yml" if merged else "weekly_recovery_admission.yml"
    text = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
    bootstrap, remaining = text.split("        run: |\n", 1)
    phase = bootstrap.split("EVENT_PHASE: ", 1)[1].splitlines()[0]
    code, remaining = remaining.split("\n      - name:", 1)
    assert "uses:" not in bootstrap and "pip install" not in bootstrap
    assert "ref: ${{ steps.context.outputs.trusted_sha }}" in remaining
    assert "persist-credentials: false" in remaining
    assert "ref: ${{ github.sha }}" not in text and "ref: ${{ github.event.pull_request" not in text
    pr = {"number": 1, "state": "closed" if merged else "open", "merged": merged,
          "merge_commit_sha": MERGE, "merged_by": {"id": 17},
          "head": {"sha": HEAD, "ref": "data/weekly-recovery-2026-12-21", "repo": {"id": 10, "full_name": REPO}},
          "base": {"sha": MERGE if merged else BASE, "ref": "main", "repo": {"id": 10, "full_name": REPO}}}
    event = {"number": 1, "action": action, "pull_request": copy.deepcopy(pr)}
    routes = {"": {"id": 10, "full_name": REPO, "default_branch": "main", "owner": {"id": 17}},
              "/pulls/1": pr, "/git/ref/heads/main": {"object": {"sha": MERGE if merged else BASE}},
              "/git/commits/" + MERGE: {"sha": MERGE, "parents": [{"sha": BASE}]},
              "/git/commits/" + HEAD: {"sha": HEAD, "parents": [{"sha": BASE}]}}
    mutations = {
        "fork": (pr["head"]["repo"], "id", 11),
        "stale_head": (pr["head"], "sha", "d" * 40),
        "main_advanced": (routes["/git/ref/heads/main"]["object"], "sha", "d" * 40),
        "repository": (routes[""], "id", 11),
        "default_branch": (routes[""], "default_branch", "other"),
        "action": (event, "action", "edited"),
        "sha": (pr["head"], "sha", "invalid"),
        "parent": (routes["/git/commits/" + HEAD]["parents"][0], "sha", "d" * 40),
        "merge": (pr, "merge_commit_sha", "d" * 40),
        "authorizer": (pr["merged_by"], "id", 18),
        "merge_shape": (routes["/git/commits/" + MERGE], "parents", [{"sha": BASE}, {"sha": HEAD}]),
        "payload_base": (event["pull_request"]["base"], "sha", "d" * 40),
        "original_base": (event["pull_request"]["base"], "sha", BASE),
    }
    if defect in mutations:
        target, key, value = mutations[defect]
        target[key] = value
    event_path, output = tmp_path / "event.json", tmp_path / "output"
    event_path.write_text(json.dumps(event), encoding="utf-8")
    for key, value in {"GITHUB_REPOSITORY": REPO, "GITHUB_REPOSITORY_ID": "10", "GITHUB_TOKEN": "synthetic",
                       "GITHUB_EVENT_NAME": "pull_request_target", "GITHUB_EVENT_PATH": str(event_path),
                       "GITHUB_OUTPUT": str(output), "EVENT_PHASE": phase,
                       "GITHUB_SHA": "e" * 40, "GITHUB_WORKFLOW_SHA": "f" * 40}.items():
        monkeypatch.setenv(key, value)
    class Connection:
        def __init__(self, host, timeout):
            assert host == "api.github.com" and timeout == 30

        def request(self, method, path, headers):
            assert method == "GET" and headers["Authorization"] == "Bearer synthetic"
            self.data = routes[path.removeprefix("/repos/" + REPO)]

        def getresponse(self):
            return SimpleNamespace(status=302 if defect == "redirect" else 200,
                                   read=lambda limit: json.dumps(self.data).encode())

        def close(self):
            pass

    monkeypatch.setattr(http.client, "HTTPSConnection", Connection)
    if defect not in (None, "original_base"):
        with pytest.raises(ValueError, match="Untrusted weekly"):
            exec(compile(textwrap.dedent(code), name, "exec"), {})
        assert not output.exists()
    else:
        exec(compile(textwrap.dedent(code), name, "exec"), {})
        assert output.read_text() == "trusted_sha=" + BASE + "\n"
