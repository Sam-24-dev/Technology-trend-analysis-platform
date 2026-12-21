"""Historical evidence comes from an independent, immutable synthetic Git tree."""

import json
from datetime import datetime, timezone

import pytest

from quality.weekly_artifact_integrity import HISTORICAL_PATHS
from scripts.load_weekly_historical import load_base_historical
from tests.test_community_recovery_manifest import archive as historical_fixture
from tests.test_prepare_weekly_data_commit import BASE, FakeClient

NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)


@pytest.fixture
def historical_git(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    proof, frozen = historical_fixture(source)
    client = FakeClient()
    for path, data in frozen.items():
        client._add(client.before, path.relative_to(source).as_posix(), data)
    output = tmp_path / "output"
    output.mkdir()
    return client, output, proof, frozen


def test_historical_snapshot_is_retrieved_from_immutable_base(historical_git):
    client, output, expected, _ = historical_git
    root, proof = load_base_historical(client, BASE, output_root=output, clock=lambda: NOW)
    assert proof == {"git_commit": BASE, "sha256": expected["sha256"]}
    assert set(proof["sha256"]) == HISTORICAL_PATHS
    assert all((root / name).is_file() for name in HISTORICAL_PATHS)
    assert ("GET", "/git/commits/" + BASE) in client.calls


def test_missing_receipt_is_explicitly_unavailable(historical_git):
    client, output, _, _ = historical_git
    del client.before["datos/source_packages/reddit/receipt.json"]
    assert load_base_historical(client, BASE, output_root=output, clock=lambda: NOW) == (None, None)


@pytest.mark.parametrize("defect", ["missing", "mode", "tampered", "date", "tree", "commit"])
def test_presented_corrupt_or_ambiguous_historical_evidence_is_rejected(historical_git, defect):
    client, output, _, _ = historical_git
    name = "frontend/assets/data/reddit_interseccion_history.json"
    if defect == "missing":
        del client.before[name]
    elif defect == "mode":
        client.before[name]["mode"] = "120000"
    elif defect == "tampered":
        client._add(client.before, name, b"invalid json")
    elif defect == "date":
        bridge = json.loads(client.blobs[client.before[name]["sha"]])
        bridge["source_provenance"]["source_date_utc"] = "2099-01-01"
        client._add(client.before, name, json.dumps(bridge).encode())
    elif defect == "tree":
        client.before["README.md"]["path"] = "../README.md"
    else:
        client.main = "e" * 40
        with pytest.raises(ValueError, match="Invalid historical base"):
            load_base_historical(client, "bad", output_root=output, clock=lambda: NOW)
        return
    with pytest.raises((ValueError, KeyError)):
        load_base_historical(client, BASE, output_root=output, clock=lambda: NOW)
