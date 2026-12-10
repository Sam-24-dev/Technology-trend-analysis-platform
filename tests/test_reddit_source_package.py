"""Fixture-only checks for the local Reddit source package."""

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from requests.exceptions import RequestException

from reddit_etl import RedditETL, write_source_package_receipt
from exceptions import ETLExtractionError
from reddit_source_package import REDDIT_SCOPE
from scripts import check_reddit_package_admission as gate

RUNNER = Path(__file__).resolve().parent.parent / "automation" / "run_reddit_baseline.ps1"
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell.exe")


def _csvs(root: Path):
    data = root / "datos"
    data.mkdir()
    (data / "reddit_sentimiento_frameworks.csv").write_bytes(
        b"framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\nPython,2,1,1,0,50,50,0\n"
    )
    (data / "reddit_temas_emergentes.csv").write_bytes(b"tema,menciones\nPython,2\n")


def test_receipt_binds_exact_aggregates_and_extractor_utc_window(tmp_path):
    _csvs(tmp_path)
    start = datetime(2026, 9, 28, 2, 0, tzinfo=timezone.utc)
    end = datetime(2026, 9, 28, 2, 5, tzinfo=timezone.utc)
    receipt = write_source_package_receipt(
        tmp_path, start, end, datetime(2026, 9, 28, tzinfo=timezone.utc),
        ["webdev", "Python"], 2,
    )
    payload = json.loads(receipt.read_text(encoding="utf-8"))
    assert payload["extraction_started_at_utc"] == "2026-09-28T02:00:00Z"
    assert payload["extraction_finished_at_utc"] == "2026-09-28T02:05:00Z"
    assert payload["reference_date_utc"] == "2026-09-28"
    assert payload["source_date_utc"] == "2026-09-28"
    assert payload["scope"] == ["webdev", "Python"]
    assert payload["posts_count"] == 2
    assert payload["outputs"]["reddit_temas_emergentes.csv"]["mentions_total"] == 2
    assert payload["outputs"]["reddit_sentimiento_frameworks.csv"]["sha256"] == hashlib.sha256(
        (tmp_path / "datos" / "reddit_sentimiento_frameworks.csv").read_bytes()
    ).hexdigest()


@pytest.mark.parametrize("invalid", ["missing", "malformed", "malformed_sentiment", "midnight"])
def test_receipt_rejects_bad_outputs_or_utc_date_disagreement(tmp_path, invalid):
    _csvs(tmp_path)
    if invalid == "missing":
        (tmp_path / "datos" / "reddit_temas_emergentes.csv").unlink()
    elif invalid == "malformed":
        (tmp_path / "datos" / "reddit_temas_emergentes.csv").write_bytes(b"tema,menciones\nPython,nope\n")
    elif invalid == "malformed_sentiment":
        (tmp_path / "datos" / "reddit_sentimiento_frameworks.csv").write_bytes(
            b"framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\nPython,2,bad,1,0,50,50,0\n"
        )
    end = datetime(2026, 9, 29 if invalid == "midnight" else 28, 2, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        write_source_package_receipt(
            tmp_path, datetime(2026, 9, 28, 2, tzinfo=timezone.utc), end,
            datetime(2026, 9, 28, tzinfo=timezone.utc), ["webdev"], 2,
        )
    assert not (tmp_path / "datos" / "source_packages" / "reddit" / "receipt.json").exists()


def test_strict_extraction_rejects_partial_target_without_raw_receipt(tmp_path):
    etl = RedditETL()
    with (
        patch("reddit_etl._split_subreddit_targets", return_value=["webdev", "Python"]),
        patch.object(etl, "_extraer_posts_json", side_effect=[[{"post_id": "one"}], []]),
        patch.object(etl, "_extraer_posts_rss", return_value=[]),
        patch("reddit_etl.time.sleep"),
    ):
        with pytest.raises(ETLExtractionError):
            etl.extraer_posts(limit=2, strict=True)
    assert etl.extraction_started_at_utc is not None
    assert etl.extraction_finished_at_utc is None


def test_strict_extraction_rejects_unvisited_configured_target():
    etl = RedditETL()
    with (
        patch("reddit_etl._split_subreddit_targets", return_value=["webdev", "Python"]),
        patch.object(etl, "_extraer_posts_json", return_value=[{"post_id": "one"}]),
        patch("reddit_etl.time.sleep"),
    ):
        with pytest.raises(ETLExtractionError):
            etl.extraer_posts(limit=1, strict=True)


def test_strict_json_rejects_page_failure_after_posts():
    etl = RedditETL()

    class Response:
        status_code = 200

        def json(self):
            return {"data": {"children": [{"data": {"is_self": True, "id": "one"}}], "after": "next"}}

    with (
        patch("reddit_etl.requests.get", side_effect=[Response(), RequestException("network")]),
        patch("reddit_etl.time.sleep"),
    ):
        etl._strict_source_package = True
        with pytest.raises(ETLExtractionError):
            etl._extraer_posts_json("webdev", 2)


def test_strict_json_rejects_page_failure_after_non_self_page():
    etl = RedditETL()

    class Response:
        status_code = 200

        def json(self):
            return {"data": {"children": [{"data": {"is_self": False, "id": "link"}}], "after": "next"}}

    with (
        patch("reddit_etl.requests.get", side_effect=[Response(), RequestException("network")]),
        patch("reddit_etl.time.sleep"),
    ):
        etl._strict_source_package = True
        with pytest.raises(ETLExtractionError):
            etl._extraer_posts_json("webdev", 2)


def test_strict_rss_accepts_later_redundant_feed_after_first_feed_fails(monkeypatch):
    etl = RedditETL()
    etl._strict_source_package = True
    monkeypatch.setenv("REDDIT_RSS_MAX_ATTEMPTS", "2")
    monkeypatch.setenv("REDDIT_RSS_FEED_DELAY_SECONDS", "0")

    class Response:
        status_code = 200
        text = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <id>t3_one</id><title>Python and FastAPI</title>
        <published>2026-09-28T02:00:00Z</published></entry></feed>"""

    with (
        patch("reddit_etl.requests.get", side_effect=[
            RequestException("first attempt"), RequestException("second attempt"), Response(),
        ]) as request,
        patch("reddit_etl.time.sleep"),
    ):
        posts = etl._extraer_posts_rss("webdev", 1)

    assert [post["post_id"] for post in posts] == ["one"]
    assert request.call_count == 3


def test_strict_rss_target_with_no_usable_feed_fails_closed(monkeypatch):
    etl = RedditETL()
    monkeypatch.setenv("REDDIT_RSS_MAX_ATTEMPTS", "1")
    monkeypatch.setenv("REDDIT_RSS_FEED_DELAY_SECONDS", "0")

    class Failure:
        status_code = 503

    with (
        patch.object(etl, "_extraer_posts_json", return_value=[]),
        patch("reddit_etl.requests.get", return_value=Failure()),
        patch("reddit_etl.time.sleep"),
        pytest.raises(ETLExtractionError),
    ):
        etl.extraer_posts("webdev", limit=1, strict=True)


def test_sunday_runner_stages_only_source_package_after_coverage_and_validation():
    runner = RUNNER.read_text(encoding="utf-8")
    assert '"backend\\reddit_etl.py", "--source-package"' in runner
    assert '"datos/source_packages/reddit/receipt.json"' in runner
    assert '"datos/reddit_sentimiento_frameworks.csv"' in runner
    assert '"datos/reddit_temas_emergentes.csv"' in runner
    assert "0.85" in runner
    assert runner.index("Assert-RedditSourcePackage") < runner.index('Run-Step "git worktree add"')
    assert "trend_score" not in runner
    assert "sync_assets" not in runner
    assert "frontend\\assets" not in runner
    assert "--max-source-age-hours" not in runner
    assert "logs\\etl_" not in runner


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell is required")
@pytest.mark.parametrize("mentions,passes", [(800, True), (700, False)])
def test_runner_receipt_and_85_percent_guard_on_fixture(tmp_path, mentions, passes):
    automation = tmp_path / "automation"
    automation.mkdir()
    shutil.copy2(RUNNER.parent / "reddit_output_transaction.psm1", automation)
    data = tmp_path / "datos"
    data.mkdir()
    (data / "reddit_sentimiento_frameworks.csv").write_text(
        "framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\nPython,1,1,0,0,100,0,0\n",
        encoding="utf-8",
    )
    (data / "reddit_temas_emergentes.csv").write_text(
        f"tema,menciones\nPython,{mentions}\n", encoding="utf-8"
    )
    date = "2026-09-28"
    for dataset, name in (
        ("reddit_sentimiento", "reddit_sentimiento_frameworks.csv"),
        ("reddit_temas", "reddit_temas_emergentes.csv"),
    ):
        for path in (
            data / "latest" / name,
            data / "history" / dataset / "year=2026" / "month=09" / "day=28" / name,
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(data / name, path)
    start = datetime(2026, 9, 28, 2, tzinfo=timezone.utc)
    write_source_package_receipt(tmp_path, start, start, start, [f"r{i}" for i in range(10)], 800)
    runner = RUNNER.read_text(encoding="utf-8")
    harness = automation / "guard_fixture.ps1"
    harness.write_text(
        runner[: runner.index("Set-Location $repo")]
        + f'\n$utcDate = "{date}"\n$parts = $utcDate.Split("-")\nAssert-RedditSourcePackage -BaselineMentions 900\n',
        encoding="utf-8",
    )
    result = subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-File", str(harness)],
        env=os.environ.copy(), capture_output=True, text=True, check=False,
    )
    assert (result.returncode == 0) is passes, result.stderr


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell is required")
@pytest.mark.parametrize("failure", ["add", "commit", "push", "pr", "index", "coherent", "hook", "hook_index", "hook_package", "restore", "success"])
def test_real_local_git_publication_isolates_main(tmp_path, failure):
    repo = tmp_path / "producer"
    remote = tmp_path / "remote.git"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)

    def git(*args, check=True):
        return subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, check=check,
        )

    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "core.autocrlf", "false")
    git("config", "core.hooksPath", str(repo / ".git" / "hooks"))
    git("remote", "add", "origin", str(remote))
    (repo / ".gitignore").write_text("datos/latest/\nautomation/\n", encoding="utf-8")
    shutil.copy2(RUNNER.parent.parent / ".gitattributes", repo)
    data = repo / "datos"
    data.mkdir()
    sentiment = data / "reddit_sentimiento_frameworks.csv"
    topics = data / "reddit_temas_emergentes.csv"
    receipt = data / "source_packages" / "reddit" / "receipt.json"
    ignored = data / "latest" / "reddit_temas_emergentes.csv"
    sentiment.write_bytes(b"framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\r\nPython,2,1,1,0,50,50,0\r\n")
    sentiment_before = sentiment.read_bytes()
    topics.write_bytes(b"tema,menciones\nPython,900\n")
    git("add", ".gitignore", ".gitattributes", "datos/reddit_sentimiento_frameworks.csv", "datos/reddit_temas_emergentes.csv")
    git("commit", "-qm", "fixture baseline")
    git("branch", "-M", "main")
    git("push", "-q", "origin", "main")
    baseline = git("rev-parse", "HEAD").stdout.strip()
    automation = repo / "automation"
    automation.mkdir()
    shutil.copy2(RUNNER.parent / "reddit_output_transaction.psm1", automation)
    package = tmp_path / "package"
    package.mkdir()
    _csvs(package)
    (package / "datos/reddit_sentimiento_frameworks.csv").write_bytes(sentiment_before)
    (package / "datos/reddit_temas_emergentes.csv").write_bytes(b"tema,menciones\r\nPython,800\r\n")
    finish = datetime.now(timezone.utc).replace(microsecond=0)
    write_source_package_receipt(package, finish, finish, finish, list(REDDIT_SCOPE), 800)
    replacement = tmp_path / "replacement"
    shutil.copytree(package, replacement)
    (replacement / "datos/reddit_temas_emergentes.csv").write_bytes(b"tema,menciones\r\nPython,801\r\n")
    write_source_package_receipt(replacement, finish, finish, finish, list(REDDIT_SCOPE), 801)
    hooks = repo / ".git" / "hooks"
    if failure in {"commit", "push"}:
        hook = hooks / f"pre-{failure}"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        os.chmod(hook, 0o700)
    if failure in {"hook", "hook_index"}:
        hook = hooks / ("pre-commit" if failure == "hook" else "post-commit")
        hook.write_text('#!/bin/sh\nprintf "extra" > extra.txt\ngit add extra.txt\n', encoding="utf-8")
        os.chmod(hook, 0o700)
    if failure == "hook_package":
        alternate = package / "alternate.json"
        payload = json.loads((package / "datos/source_packages/reddit/receipt.json").read_bytes())
        payload["posts_count"] += 1
        alternate.write_text(json.dumps(payload))
        hook = hooks / "pre-commit"
        hook.write_text("#!/bin/sh\ncp '" + alternate.as_posix() + "' datos/source_packages/reddit/receipt.json\ngit add datos/source_packages/reddit/receipt.json\n")
        os.chmod(hook, 0o700)

    runner = RUNNER.read_text(encoding="utf-8")
    preamble = runner[: runner.index("Set-Location $repo")].replace(
        '(Join-Path $repo "scripts/check_reddit_package_admission.py")',
        '"' + str(RUNNER.parent.parent / "scripts/check_reddit_package_admission.py") + '"')
    preamble = preamble.replace('    Run-Step "git commit"',
                                '    Write-Output "ADMITTED_INDEX=$admittedIndex"\n'
                                '    git -C $publication ls-files --stage | ForEach-Object { Write-Output "ADMITTED_ENTRY=$_" }\n'
                                '    Run-Step "git commit"')
    harness = automation / "publication_fixture.ps1"
    harness.write_text(
        preamble
        + r'''
$branch = "reddit-source-fixture"
$ignoredOutputs = @("datos/latest/reddit_temas_emergentes.csv")
$outputSnapshot = New-RedditOutputSnapshot -ProjectRoot $repo -RelativePaths @(
  "datos/reddit_sentimiento_frameworks.csv",
  "datos/reddit_temas_emergentes.csv",
  "datos/source_packages/reddit/receipt.json",
  "datos/latest/reddit_temas_emergentes.csv"
)
Write-Host "SNAPSHOT_ROOT=$($outputSnapshot.BackupRoot)"
Copy-Item -LiteralPath "__PACKAGE__/datos/reddit_sentimiento_frameworks.csv" -Destination (Join-Path $repo "datos/reddit_sentimiento_frameworks.csv")
Copy-Item -LiteralPath "__PACKAGE__/datos/reddit_temas_emergentes.csv" -Destination (Join-Path $repo "datos/reddit_temas_emergentes.csv")
$latest = Join-Path $repo "datos/latest/reddit_temas_emergentes.csv"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $latest) | Out-Null
Set-Content -LiteralPath $latest -Value "ignored-new" -NoNewline
if ("__FAILURE__" -ne "add") {
  $receipt = Join-Path $repo "datos/source_packages/reddit/receipt.json"
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $receipt) | Out-Null
  Copy-Item -LiteralPath "__PACKAGE__/datos/source_packages/reddit/receipt.json" -Destination $receipt
}
if ("__FAILURE__" -eq "index") {
  Set-Content -LiteralPath (Join-Path $repo "extra.txt") -Value "extra" -NoNewline
  git add extra.txt
}
function Invoke-PublicationCheck {
  param([string]$Head)
  Assert-CleanWorktree
  Assert-PreparedMainSha
  Write-Host "ACCEPTED_COMMIT=$Head"
  git push origin "${Head}:refs/heads/$branch" | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "fixture push failure" }
  if ("__FAILURE__" -eq "pr") { throw "fixture PR failure" }
  return "https://example.invalid/pr"
}
Set-Location $repo
$PreparedMainSha = (git rev-parse HEAD).Trim()
$py = "__PYTHON__"
if ("__FAILURE__" -eq "add") { $sourceReceipt = ('a' * 64) }
else { $sourceReceipt = Assert-LocalRedditAdmission -Worktree }
if ("__FAILURE__" -eq "coherent") {
  Copy-Item -LiteralPath "__REPLACEMENT__/datos/reddit_temas_emergentes.csv" -Destination (Join-Path $repo "datos/reddit_temas_emergentes.csv")
  Copy-Item -LiteralPath "__REPLACEMENT__/datos/source_packages/reddit/receipt.json" -Destination (Join-Path $repo "datos/source_packages/reddit/receipt.json")
}
if ("__FAILURE__" -eq "restore") {
  Remove-Item -LiteralPath $outputSnapshot.Entries[0].Backup
}
Invoke-SourcePublication -Snapshot $outputSnapshot -ExpectedReceipt $sourceReceipt
'''.replace("__FAILURE__", failure).replace("__PACKAGE__", package.as_posix())
        .replace("__PYTHON__", os.sys.executable).replace("__REPLACEMENT__", replacement.as_posix()),
        encoding="utf-8",
    )
    result = subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-File", str(harness)],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    if failure == "success":
        assert result.returncode == 0, result.stdout + result.stderr
        assert "REDDIT_SOURCE_LOCAL_FILES_RESTORED=1" in result.stdout
        assert not git("status", "--porcelain").stdout
        assert git("branch", "--show-current").stdout.strip() == "main"
        assert subprocess.run(["git", "--git-dir", str(remote), "show-ref", "--verify", "--quiet", "refs/heads/reddit-source-fixture"]).returncode == 0
        accepted = next(line.split("=", 1)[1] for line in result.stdout.splitlines() if line.startswith("ACCEPTED_COMMIT="))
        admitted = next(line.split("=", 1)[1] for line in result.stdout.splitlines() if line.startswith("ADMITTED_INDEX="))
        entries = {}
        for line in result.stdout.splitlines():
            if line.startswith("ADMITTED_ENTRY="):
                metadata, path = line.removeprefix("ADMITTED_ENTRY=").split("\t", 1)
                mode, oid, stage = metadata.split()
                assert stage == "0" and path.encode() not in entries
                entries[path.encode()] = (mode.encode(), oid.encode())
        assert gate.fingerprint(entries) == admitted
        assert gate.manifest(repo, accepted) == entries
        assert git("rev-parse", "refs/heads/reddit-source-fixture").stdout.strip() == accepted
        remote_sha = subprocess.run(["git", "--git-dir", str(remote), "rev-parse", "refs/heads/reddit-source-fixture"],
                                    capture_output=True, text=True, check=True).stdout.strip()
        assert remote_sha == accepted
        assert git("rev-list", "--parents", "-n", "1", accepted).stdout.split() == [accepted, baseline]
        blobs = {path: gate.git(repo, "cat-file", "blob", accepted + ":" + path) for path in gate.PATHS}
        assert [blobs[path] for path in gate.PATHS[:2]] == [(package / path).read_bytes() for path in gate.PATHS[:2]]
        assert blobs[gate.PATHS[0]] == sentiment_before
        assert gate.receipt_identity(blobs[gate.PATHS[2]]) == gate.receipt_identity((package / gate.PATHS[2]).read_bytes())
        assert gate.admit_blobs(repo, baseline, blobs)["eligibility"] == "pass"
        return
    assert result.returncode != 0, result.stdout + result.stderr
    assert git("branch", "--show-current").stdout.strip() == "main"
    assert git("rev-parse", "HEAD").stdout.strip() == baseline
    assert git("ls-remote", "origin", "refs/heads/main").stdout.split()[0] == baseline
    if failure == "restore":
        assert "Producer restoration not verified" in result.stderr
        assert "REDDIT_SOURCE_LOCAL_FILE_RESTORE_FAILED=1" in result.stdout
        assert "REDDIT_SOURCE_LOCAL_FILES_RESTORED=1" not in result.stdout
        assert topics.read_bytes() == (package / gate.PATHS[1]).read_bytes()
        assert receipt.exists()
    else:
        assert "REDDIT_SOURCE_LOCAL_FILES_RESTORED=1" in result.stdout
        assert sentiment.read_bytes() == sentiment_before
        assert topics.read_bytes() == b"tema,menciones\nPython,900\n"
        assert not receipt.exists() and not ignored.exists()
        assert not git("diff", "--name-only").stdout
        assert "REDDIT_SOURCE_LOCAL_FILE_RESTORE_FAILED=1" not in result.stdout
    if failure == "index":
        assert "Producer main not verified at clean-main" in result.stderr
        assert git("status", "--porcelain").stdout.splitlines() == ["A  extra.txt"]
        assert git("show", ":extra.txt").stdout == "extra"
        snapshot = Path(next(line.split("=", 1)[1] for line in result.stdout.splitlines()
                             if line.startswith("SNAPSHOT_ROOT=")))
        assert (snapshot / "0000.bin").read_bytes() == sentiment_before
        assert (snapshot / "0001.bin").read_bytes() == topics.read_bytes()
    remote_branch = git("ls-remote", "origin", "refs/heads/reddit-source-fixture").stdout
    assert "REDDIT_SOURCE_PUBLICATION_FAILED=1" in result.stdout
    assert bool(remote_branch) is (failure == "pr")
    assert ("ACCEPTED_COMMIT=" in result.stdout) is (failure in {"pr", "push"})
    if failure in {"pr", "push", "restore"}:
        retained = git("rev-parse", "refs/heads/reddit-source-fixture").stdout.strip()
        assert gate.admit(repo, baseline, retained)["eligibility"] == "pass"
    if failure in {"hook", "hook_index", "hook_package", "index", "coherent", "add", "commit"}:
        assert not git("for-each-ref", "refs/heads/reddit-source-fixture").stdout
