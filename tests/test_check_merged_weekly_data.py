"""No deployment occurs unless exact merged data and source proof remain valid."""

from copy import deepcopy

import pytest
from quality.weekly_artifact_integrity import CORE_UI_PATHS

from scripts.check_merged_weekly_data import check_merged_weekly_data

HEAD, MERGE = "a" * 40, "b" * 40
FILES = {name: {"sha256": "c" * 64, "size": 12, "mode": "100644"} for name in CORE_UI_PATHS}
EXPECTED = {"repository_id": 10, "owner_id": 20, "pr_number": 1, "head_sha": HEAD,
            "merge_sha": MERGE, "run_started_utc": "2026-12-14T08:17:00Z", "files": FILES}


class Client:
    def __init__(self):
        self.value = {"repository_id": 10, "head_repository_id": 10, "number": 1, "state": "closed",
                      "merged": True, "merged_by_id": 20, "base": "main",
                      "branch": "data/weekly-recovery-2026-12-14", "head_sha": HEAD,
                      "merge_sha": MERGE, "main_sha": MERGE, "files": deepcopy(FILES)}
    def merged_snapshot(self, number):
        assert number == 1
        return dict(self.value)


def test_exact_manual_merge_with_fresh_proof_passes():
    assert check_merged_weekly_data(Client(), expected=EXPECTED, verify=lambda: True) == {
        "merge_sha": MERGE, "pr_number": 1}


@pytest.mark.parametrize("field,value", [("merged", False), ("state", "open"), ("merged_by_id", 21),
    ("head_repository_id", 11), ("head_sha", "d" * 40), ("merge_sha", "e" * 40),
    ("main_sha", "f" * 40), ("branch", "other"), ("files", {})])
def test_incorrect_merge_or_files_are_rejected(field, value):
    client = Client()
    client.value[field] = value
    with pytest.raises(ValueError):
        check_merged_weekly_data(client, expected=EXPECTED, verify=lambda: True)


def test_expired_or_invalid_bundle_is_not_admitted():
    with pytest.raises(ValueError, match="did not pass"):
        check_merged_weekly_data(Client(), expected=EXPECTED, verify=lambda: False)


def test_changed_merge_during_verification_is_not_admitted():
    client = Client()
    def change():
        client.value["main_sha"] = "f" * 40
        return True
    with pytest.raises(ValueError, match="differ"):
        check_merged_weekly_data(client, expected=EXPECTED, verify=change)


def test_nested_file_mutation_during_verification_is_rejected():
    client = Client()
    expected = deepcopy(EXPECTED)
    def change():
        name = next(iter(client.value["files"]))
        client.value["files"][name]["sha256"] = "d" * 64
        expected["files"][name]["sha256"] = "d" * 64
        return True
    with pytest.raises(ValueError, match="differ"):
        check_merged_weekly_data(client, expected=expected, verify=change)


def test_boolean_file_size_is_not_accepted_as_integer():
    client = Client()
    expected = deepcopy(EXPECTED)
    name = next(iter(client.value["files"]))
    expected["files"][name]["size"] = 1
    client.value["files"][name]["size"] = True
    with pytest.raises(ValueError, match="authenticated file inventory"):
        check_merged_weekly_data(client, expected=expected, verify=lambda: True)


@pytest.mark.parametrize("path", ["datos/latest/../private", "frontend/assets/data//bad", "other/file"])
def test_unexpected_paths_are_rejected(path):
    expected = dict(EXPECTED, files={path: next(iter(FILES.values()))})
    with pytest.raises(ValueError, match="inventory"):
        check_merged_weekly_data(Client(), expected=expected, verify=lambda: True)
