"""Build Git objects only from an independently admitted synthetic bundle."""

import base64
import hashlib
import io
import json
import stat
import zipfile

import pytest

from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS
from scripts.build_admitted_weekly_bundle import build_admitted_weekly_bundle
from scripts.github_weekly_client import API, REPOSITORY, GitHubWeeklyClient
from scripts.prepare_weekly_data_commit import parse_weekly_commit_message, prepare_weekly_data_commit, weekly_commit_message
from tests.test_etl_run_admission import EXPECTED
from tests.test_community_recovery_manifest import archive as make_historical_fixture
from tests.test_github_weekly_client import Response

pytest_plugins = ["tests.test_build_admitted_weekly_bundle"]
BASE = "a" * 40
OLD_TREE = "b" * 40
NEW_TREE = "c" * 40
COMMIT = "d" * 40
PRODUCER = {"run_id": 30, "attempt": 1, "workflow_id": 20, "artifact_id": 104}


@pytest.fixture
def admitted(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    def clock():
        return context["clock"]().replace(microsecond=123456)
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=clock)
    return pack(output, CORE_UI_PATHS)


def pack(output, paths):
    inventory, buffer = {}, io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path in sorted(paths):
            data = (output / path).read_bytes()
            inventory[path] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            entry = zipfile.ZipInfo(path)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(entry, data)
    encoded = buffer.getvalue()
    return {"archive": encoded, "archive_sha256": hashlib.sha256(encoded).hexdigest(),
            "inventory": inventory, "producer": dict(PRODUCER)}


@pytest.mark.parametrize("bad", [None, {}, {"run_id": True, "attempt": 1, "workflow_id": 20, "artifact_id": 104}])
def test_producer_pointer_is_strict(bad):
    with pytest.raises(ValueError):
        weekly_commit_message(bad)


def test_commit_producer_pointer_roundtrip_and_rejects_ambiguous_data():
    message = weekly_commit_message(PRODUCER)
    assert parse_weekly_commit_message(message) == PRODUCER
    for invalid in (message + "\nTTAP-run_id: 99", message.replace("TTAP-attempt: 1", "TTAP-attempt: 01")):
        with pytest.raises(ValueError):
            parse_weekly_commit_message(invalid)


@pytest.fixture
def admitted_historical(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    historical = tmp_path / "historical"
    historical.mkdir()
    proof, _ = make_historical_fixture(historical)
    output = tmp_path / "bundle"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"],
        historical_root=historical, historical_archive=proof)
    return pack(output, CORE_UI_PATHS | HISTORICAL_PATHS)


class FakeClient:
    _root = "/repos/owner/repo"

    def __init__(self):
        self.calls = []
        self.main = BASE
        self.blobs = {}
        self.before = {}
        self.after = {}
        self.commit = None
        self._add(self.before, "README.md", b"unrelated")
        self._add(self.before, "frontend/assets/data/trend_score.csv", b"stale")

    def _add(self, tree, path, content):
        parts = path.split("/")
        for index in range(1, len(parts)):
            parent = "/".join(parts[:index])
            tree.setdefault(parent, {"path": parent, "mode": "040000", "type": "tree", "sha": "f" * 40})
        sha = hashlib.sha256(content).hexdigest()[:40]
        self.blobs[sha] = content
        tree[path] = {"path": path, "mode": "100644", "type": "blob", "sha": sha}

    def _check_repository(self):
        pass

    def _request(self, method, path, payload=None):
        assert path.startswith(self._root)
        route = path.removeprefix(self._root)
        self.calls.append((method, route))
        if route == "/git/ref/heads/main":
            value = {"object": {"type": "commit", "sha": self.main}}
        elif method == "GET" and route == "/git/commits/" + BASE:
            value = {"sha": BASE, "tree": {"sha": OLD_TREE}}
        elif method == "GET" and route == "/git/commits/" + COMMIT:
            value = self.commit
        elif method == "GET" and route.startswith("/git/trees/"):
            sha = route.removeprefix("/git/trees/").removesuffix("?recursive=1")
            value = {"sha": sha, "truncated": False,
                     "tree": list((self.before if sha == OLD_TREE else self.after).values())}
        elif method == "GET" and route.startswith("/git/blobs/"):
            sha = route.removeprefix("/git/blobs/")
            data = self.blobs[sha]
            value = {"sha": sha, "encoding": "base64", "size": len(data),
                     "content": base64.b64encode(data).decode()}
        elif method == "POST" and route == "/git/trees":
            assert payload["base_tree"] == OLD_TREE
            self.after = dict(self.before)
            for entry in payload["tree"]:
                if entry.get("sha", "not-a-delete") is None:
                    self.after.pop(entry["path"])
                else:
                    self._add(self.after, entry["path"], entry["content"].encode())
            value = {"sha": NEW_TREE}
        elif method == "POST" and route == "/git/commits":
            self.commit = dict(payload, sha=COMMIT, tree={"sha": payload["tree"]},
                               parents=[{"sha": BASE, "url": "synthetic"}])
            value = {"sha": COMMIT}
        else:
            raise AssertionError("Unexpected API operation: " + route)
        return json.dumps(value).encode(), {}


def test_real_bundle_creates_verified_remote_object_without_ref(admitted):
    client = FakeClient()
    result = prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, **admitted)
    assert result == {"sha": COMMIT, "tree": NEW_TREE}
    assert {path for path, entry in client.after.items() if entry["type"] != "tree"} == CORE_UI_PATHS | {"README.md"}
    assert all("/git/refs" not in path for _, path in client.calls)
    assert ("GET", "/git/commits/" + COMMIT) in client.calls
    assert client.commit["author"]["date"] == "2026-12-14T00:00:00Z"
    manifest_path = "frontend/assets/data/run_manifest.json"
    manifest = json.loads(client.blobs[client.after[manifest_path]["sha"]])
    assert manifest["generated_at_utc"] == "2026-12-14T00:00:00.123456Z"


def test_real_github_adapter_creates_commit_with_mocked_transport(admitted):
    fake = FakeClient()
    class Session:
        trust_env = True
        def request(self, method, url, **kwargs):
            assert url.startswith(API + "/repos/" + REPOSITORY)
            route = url.removeprefix(API + "/repos/" + REPOSITORY)
            if route == "":
                return Response({"id": 10, "full_name": REPOSITORY, "private": False})
            raw, _ = fake._request(method, fake._root + route, kwargs.get("json"))
            return Response(json.loads(raw), 201 if method == "POST" else 200)
    client = GitHubWeeklyClient(repository=REPOSITORY, repository_id=10, token="synthetic", session=Session())
    assert prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, **admitted)["sha"] == COMMIT
    assert ("GET", "/git/commits/" + COMMIT) in fake.calls
    assert not any("/git/refs" in path for _, path in fake.calls)


@pytest.mark.parametrize("corrupt", [False, True])
def test_historical_source_is_preserved_and_must_match_base(admitted_historical, corrupt):
    client = FakeClient()
    protected = {path for path in HISTORICAL_PATHS if not path.startswith("frontend/assets/data/")}
    with zipfile.ZipFile(io.BytesIO(admitted_historical["archive"])) as archive:
        for path in protected:
            client._add(client.before, path, archive.read(path))
    original = {path: client.before[path]["sha"] for path in protected}
    if corrupt:
        client._add(client.before, next(iter(protected)), b"not the accredited source")
        with pytest.raises(ValueError, match="differs from the approved base"):
            prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, historical=True,
                                       **admitted_historical)
        assert not any(method == "POST" for method, _ in client.calls)
    else:
        prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, historical=True,
                                   **admitted_historical)
        assert {path: client.after[path]["sha"] for path in protected} == original


@pytest.mark.parametrize("defect", ["base", "archive", "unexpected", "mode", "verify"])
def test_rejects_untrusted_inputs_before_any_remote_write(admitted, defect):
    client = FakeClient()
    if defect == "base":
        client.main = "e" * 40
    elif defect == "archive":
        admitted["archive"] += b"altered"
    elif defect == "unexpected":
        client._add(client.before, "frontend/assets/data/unexpected.json", b"{}")
    elif defect == "mode":
        client.before["frontend/assets/data/trend_score.csv"]["mode"] = "120000"
    with pytest.raises(ValueError):
        prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: defect != "verify", **admitted)
    assert not any(method == "POST" for method, _ in client.calls)


@pytest.mark.parametrize("defect", ["extra_file", "extra_directory", "bad_directory_mode", "modified_unrelated",
                                    "wrong_blob", "wrong_parent"])
def test_rejects_tampered_tree_or_commit(admitted, defect):
    client = FakeClient()
    original = client._request
    def request(method, path, payload=None):
        raw, headers = original(method, path, payload)
        if method == "POST" and path.endswith("/git/trees"):
            if defect == "extra_file":
                client._add(client.after, "evil.txt", b"unexpected")
            elif defect in ("extra_directory", "bad_directory_mode"):
                client.after["intruder"] = {"path": "intruder", "type": "tree", "sha": "e" * 40,
                                            "mode": "040000" if defect == "extra_directory" else "120000"}
            elif defect == "modified_unrelated":
                client._add(client.after, "README.md", b"modified")
            elif defect == "wrong_blob":
                client._add(client.after, next(iter(CORE_UI_PATHS)), b"modified")
        if method == "POST" and path.endswith("/git/commits") and defect == "wrong_parent":
            client.commit["parents"] = [{"sha": "e" * 40}]
        return raw, headers
    client._request = request
    with pytest.raises(ValueError):
        prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, **admitted)
    assert not any("/git/refs" in path for _, path in client.calls)
