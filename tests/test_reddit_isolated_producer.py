"""Offline real-Git tests for the isolated producer workspace."""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from scripts import check_reddit_package_admission as gate

ROOT = Path(__file__).resolve().parents[1]
PS = shutil.which("powershell.exe") or shutil.which("pwsh")
SENTIMENT = b"framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\nPython,2,1,1,0,50,50,0\n"
TOPICS = b"tema,menciones\nPython,800\n"


@pytest.mark.skipif(not PS, reason="PowerShell is required")
@pytest.mark.parametrize("scenario", ["success", "extract_failure", "foreign_change"])
def test_isolated_extraction_never_restores_producer_outputs(tmp_path, scenario):
    producer = tmp_path / "producer"
    producer.mkdir()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    package = tmp_path / "package"
    package.mkdir()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    day = now.date().isoformat()
    stamp = now.isoformat().replace("+00:00", "Z")
    paths = ("reddit_sentimiento_frameworks.csv", "reddit_temas_emergentes.csv")
    for name, data in zip(paths, (SENTIMENT, TOPICS)):
        (package / name).write_bytes(data)
    receipt = {
        "source": "reddit", "reference_date_utc": day, "source_date_utc": day,
        "extraction_started_at_utc": stamp, "extraction_finished_at_utc": stamp,
        "scope": ["webdev", "programming", "learnprogramming", "Python", "javascript", "typescript",
                  "reactjs", "node", "devops", "MachineLearning"], "posts_count": 800,
        "outputs": {paths[0]: {"rows": 1, "sha256": hashlib.sha256(SENTIMENT).hexdigest()},
                    paths[1]: {"rows": 1, "sha256": hashlib.sha256(TOPICS).hexdigest(), "mentions_total": 800}},
    }
    (package / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")

    def write(path, contents):
        target = producer / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")

    write(".gitignore", "datos/latest/\ndatos/history/\ndatos/metadata/\nlogs/\n.env\n")
    write(".env", "FIXTURE_SETTING=dummy\n")
    env_before = (producer / ".env").read_bytes()
    write("datos/reddit_sentimiento_frameworks.csv", SENTIMENT.decode())
    write("datos/reddit_temas_emergentes.csv", "tema,menciones\nPython,900\n")
    for rel in ("backend/config/settings.py", "backend/reddit_source_package.py",
                "scripts/check_reddit_package_admission.py", "automation/reddit_output_transaction.psm1"):
        target = producer / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    write("backend/config/__init__.py", "")
    write("backend/reddit_etl.py", '''import os, shutil, sys
from pathlib import Path
from config.settings import PROYECTO_ROOT, DATOS_DIR, DATOS_LATEST_DIR, DATOS_HISTORY_DIR
assert Path.cwd() == PROYECTO_ROOT and os.environ.get("FIXTURE_SETTING") == "dummy"
assert Path(sys.executable).resolve() == Path(os.environ["FIXTURE_PYTHON"]).resolve()
assert not (PROYECTO_ROOT / ".env").exists()
assert os.environ.get("DATA_WRITE_HISTORY_CSV") == "1"
package = Path(os.environ["FIXTURE_PACKAGE"])
day = os.environ["ETL_REFERENCE_DATE_UTC"].split("-")
for dataset, name in (("reddit_sentimiento", "reddit_sentimiento_frameworks.csv"), ("reddit_temas", "reddit_temas_emergentes.csv")):
    for target in (DATOS_DIR / name, DATOS_LATEST_DIR / name, DATOS_HISTORY_DIR / dataset / ("year=" + day[0]) / ("month=" + day[1]) / ("day=" + day[2]) / name):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package / name, target)
receipt = DATOS_DIR / "source_packages/reddit/receipt.json"
receipt.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(package / "receipt.json", receipt)
if os.environ["FIXTURE_SCENARIO"] == "foreign_change":
    (Path(os.environ["FIXTURE_PRODUCER"]) / "datos/reddit_temas_emergentes.csv").write_bytes(b"foreign edit")
if os.environ["FIXTURE_SCENARIO"] == "extract_failure":
    sys.exit(3)
''')
    runner = (ROOT / "automation/run_reddit_baseline.ps1").read_text(encoding="utf-8")
    runner = runner.replace('$py = Join-Path $repo ".venv311\\Scripts\\python.exe"',
                            "$py = '" + sys.executable.replace("'", "''") + "'")
    runner = runner.replace("Set-Location $repo\nAssert-CleanWorktree", '''function Invoke-PublicationCheck {
  param([string]$Head)
  if ($Head) { Write-Host "PUBLISH_HEAD=$Head"; return "https://github.com/Sam-24-dev/Technology-trend-analysis-platform/pull/1" }
  return "NO_PENDING_PUBLICATION"
}
Set-Location $repo
Assert-CleanWorktree''')
    write("automation/run_reddit_baseline.ps1", runner)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("GH_", "GITHUB_", "GIT_CONFIG"))}
    env.pop("FIXTURE_SETTING", None)
    env.update(GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1",
               FIXTURE_PACKAGE=str(package), FIXTURE_PRODUCER=str(producer), FIXTURE_SCENARIO=scenario,
               FIXTURE_PYTHON=sys.executable, TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch), LOCALAPPDATA=str(scratch / "localapp"))

    def git(*args):
        return subprocess.run(["git", "-C", str(producer), *args], env=env, check=True,
                              capture_output=True, text=True, timeout=30).stdout.strip()

    git("init", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "core.hooksPath", str(producer / ".git/hooks"))
    git("add", ".")
    git("commit", "-m", "test: prepare isolated fixture")
    base = git("rev-parse", "HEAD")
    before = {p: (producer / "datos" / p).read_bytes() for p in paths}
    result = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-File",
                             str(producer / "automation/run_reddit_baseline.ps1"), "-PreparedMainSha", base],
                            cwd=producer, env=env, capture_output=True, text=True, timeout=90)
    assert (producer / "datos" / paths[0]).read_bytes() == before[paths[0]]
    assert (producer / "datos" / paths[1]).read_bytes() == (b"foreign edit" if scenario == "foreign_change" else before[paths[1]])
    assert not (producer / "datos/latest").exists()
    assert not (producer / "datos/history").exists()
    assert not (producer / "datos/source_packages/reddit/receipt.json").exists()
    assert (producer / ".env").read_bytes() == env_before
    assert "dummy" not in result.stdout + result.stderr
    assert git("rev-parse", "HEAD") == base
    if scenario == "success":
        assert result.returncode == 0, result.stdout + result.stderr
        head = next(line.split("=", 1)[1] for line in result.stdout.splitlines() if line.startswith("PUBLISH_HEAD="))
        assert git("rev-list", "--parents", "-n", "1", head).split() == [head, base]
        assert gate.admit(producer, base, head)["classification"] == "source-package"
        assert gate.git(producer, "cat-file", "blob", head + ":datos/" + paths[1]) == TOPICS
        assert ".env" not in git("ls-tree", "-r", "--name-only", head).splitlines()
        assert all(b"dummy" not in gate.git(producer, "cat-file", "blob", head + ":" + path)
                   for path in gate.PATHS)
        assert not git("status", "--porcelain")
    else:
        assert result.returncode != 0
        assert "PUBLISH_HEAD=" not in result.stdout
        assert not git("for-each-ref", "refs/heads/reddit-source-")
        assert list(scratch.glob("ttap-reddit-publication-*"))
        assert all(not (tree / ".env").exists() for tree in scratch.glob("ttap-reddit-publication-*"))
