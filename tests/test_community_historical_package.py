"""In-memory checks for current and historical package identity."""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from reddit_source_package import (
    REDDIT_SCOPE,
    inspect_historical_reddit_source_package,
    validate_reddit_source_package,
)


ROOT = Path("fixture")
FINISH = datetime(2026, 11, 16, 3, 0, tzinfo=timezone.utc)
SENTIMENT = b"framework,total_menciones,positivos,neutros,negativos,% positivo,% neutro,% negativo\nPython,2,1,1,0,50,50,0\n"
TOPICS = b"tema,menciones\nPython,2\n"


def package():
    sentiment = "reddit_sentimiento_frameworks.csv"
    topics = "reddit_temas_emergentes.csv"
    receipt = {
        "source": "reddit",
        "reference_date_utc": "2026-11-16",
        "source_date_utc": "2026-11-16",
        "extraction_started_at_utc": "2026-11-16T02:00:00Z",
        "extraction_finished_at_utc": "2026-11-16T03:00:00Z",
        "scope": list(REDDIT_SCOPE),
        "posts_count": 2,
        "outputs": {
            sentiment: {"rows": 1, "sha256": hashlib.sha256(SENTIMENT).hexdigest()},
            topics: {"rows": 1, "sha256": hashlib.sha256(TOPICS).hexdigest(), "mentions_total": 2},
        },
    }
    return {
        ROOT / "datos" / sentiment: SENTIMENT,
        ROOT / "datos" / topics: TOPICS,
        ROOT / "datos/source_packages/reddit/receipt.json": json.dumps(receipt).encode(),
    }


def reader(files):
    def read(path):
        try:
            return files[path]
        except KeyError as error:
            raise FileNotFoundError(path) from error
    return read


def test_old_package_is_historical_not_current_and_keeps_original_dates():
    files = package()
    before = dict(files)
    now = FINISH + timedelta(days=30)
    result = inspect_historical_reddit_source_package(ROOT, "2026-11-16", now=now, read_bytes=reader(files))
    assert result["classification"] == "historical_integrity_only"
    assert result["source_date_utc"] == "2026-11-16"
    assert result["extraction_finished_at_utc"] == "2026-11-16T03:00:00Z"
    assert files == before
    with pytest.raises(ValueError, match="Invalid Reddit source package"):
        validate_reddit_source_package(ROOT, "2026-11-16", now=now, read_bytes=reader(files))


@pytest.mark.parametrize("elapsed,valid", [(timedelta(hours=192), True), (timedelta(hours=192, seconds=1), False)])
def test_current_package_keeps_exact_freshness_boundary(elapsed, valid):
    files = package()
    if valid:
        assert validate_reddit_source_package(ROOT, "2026-11-16", now=FINISH + elapsed, read_bytes=reader(files))
    else:
        with pytest.raises(ValueError, match="Invalid Reddit source package"):
            validate_reddit_source_package(ROOT, "2026-11-16", now=FINISH + elapsed, read_bytes=reader(files))


@pytest.mark.parametrize("defect", ["missing", "corrupt", "duplicate", "wrong_date", "future"])
def test_history_rejects_missing_corrupt_ambiguous_or_future_evidence(defect):
    files = package()
    receipt_path = ROOT / "datos/source_packages/reddit/receipt.json"
    now = FINISH + timedelta(days=30)
    date = "2026-11-16"
    if defect == "missing":
        del files[receipt_path]
    elif defect == "corrupt":
        files[ROOT / "datos/reddit_temas_emergentes.csv"] += b"other,1\n"
    elif defect == "duplicate":
        files[receipt_path] = files[receipt_path].replace(b'{"source":', b'{"source":"reddit","source":', 1)
    elif defect == "wrong_date":
        date = "2026-11-17"
    elif defect == "future":
        now = FINISH - timedelta(seconds=1)
    with pytest.raises(ValueError, match="Invalid Reddit source package"):
        inspect_historical_reddit_source_package(ROOT, date, now=now, read_bytes=reader(files))
