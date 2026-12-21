"""Verify public assets using a synthetic HTTPS transport."""

import hashlib
import io
import json
import zipfile

import pytest

from scripts import check_live_weekly_pages as runner

pytest_plugins = ["tests.test_run_weekly_publish"]


@pytest.fixture
def pages(active_run, monkeypatch):
    reader, publisher, _, context = active_run
    archive = reader.artifacts[104]
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        content = {name.removeprefix("frontend/assets/data/"): bundle.read(name)
                   for name in bundle.namelist() if name.startswith("frontend/assets/data/")}
        inventory = {name: {"size": len(bundle.read(name)), "sha256": hashlib.sha256(bundle.read(name)).hexdigest()}
                     for name in bundle.namelist()}
    class Response:
        def __init__(self, status, body):
            self.status_code, self.body = status, body
        def iter_content(self, chunk_size):
            yield self.body
        def close(self):
            pass
    class Session:
        trust_env = True
        def get(self, url, **kwargs):
            assert url.startswith(runner.PAGES) and kwargs["allow_redirects"] is False
            name = url.rsplit("/", 1)[-1]
            return Response(200, content[name]) if name in content else Response(404, b"")
        def close(self):
            pass
    for key, value in {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "owner/repo",
                       "GITHUB_REPOSITORY_ID": "10", "GITHUB_TOKEN": "synthetic",
                       "TTAP_MERGE_SHA": "a" * 40, "TTAP_ADMITTED_INVENTORY": json.dumps(inventory)}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(runner, "REPOSITORY", "owner/repo")
    monkeypatch.setattr(runner, "GitHubWeeklyClient", lambda **kwargs: publisher)
    monkeypatch.setattr(runner.requests, "Session", Session)
    monkeypatch.setattr(runner.time, "sleep", lambda _: None)
    check = runner.check_published_recovery
    monkeypatch.setattr(runner, "check_published_recovery",
                        lambda *args, **kwargs: check(*args, clock=context["clock"], **kwargs))
    return content, publisher


def test_served_exact_assets_and_absent_reddit_pass(pages):
    assert runner.main()["community_status"] == "unavailable"


@pytest.mark.parametrize("defect", ["manifest", "stale_reddit", "stale_score", "main"])
def test_wrong_public_bytes_or_main_fail(pages, defect):
    content, client = pages
    if defect == "manifest":
        content["run_manifest.json"] = b"{}"
    elif defect == "stale_reddit":
        content["reddit_interseccion_history.json"] = b"{}"
    elif defect == "stale_score":
        content["trend_score.csv"] = b"stale"
    else:
        client.main = "e" * 40
    with pytest.raises(ValueError):
        runner.main()
