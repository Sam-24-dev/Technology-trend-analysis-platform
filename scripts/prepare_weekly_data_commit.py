"""Create an admitted data-only Git commit without changing a remote ref.

The caller must authenticate and revalidate the exact producer artifact in
``verify``.  This module never creates or updates a branch or pull request.
"""

import base64
import hashlib
import io
import json
import re
import zipfile

from quality.source_freshness import parse_recovery_utc
from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS, verify_core_ui_archive
from scripts.check_etl_run_admission import _unique

SHA = re.compile(r"[0-9a-f]{40}")
ASSETS = "frontend/assets/data/"
STALE = frozenset(ASSETS + name for name in (
    "interseccion_github_reddit.csv", "reddit_sentimiento_frameworks.csv", "reddit_temas_emergentes.csv",
    "reddit_interseccion_history.json", "reddit_sentimiento_public.json", "reddit_temas_history.json",
    "technology_profiles.json", "trend_score.csv", "trend_score_history.json",
))
BOT = {"name": "github-actions[bot]", "email": "41898282+github-actions[bot]@users.noreply.github.com"}
MESSAGE = "data: refresh weekly technology trends"


def weekly_commit_message(producer):
    """Encode untrusted lookup pointers; admission must authenticate each value."""
    names = ("run_id", "attempt", "workflow_id", "artifact_id")
    if (not isinstance(producer, dict) or set(producer) != set(names)
            or any(type(producer[name]) is not int or producer[name] <= 0 for name in names)):
        raise ValueError("Invalid producer identity")
    return MESSAGE + "\n\n" + "\n".join(f"TTAP-{name}: {producer[name]}" for name in names)


def parse_weekly_commit_message(message):
    """Parse exactly one canonical pointer record, without trusting its provenance."""
    if not isinstance(message, str):
        raise ValueError("Invalid weekly commit message")
    match = re.fullmatch(re.escape(MESSAGE) + r"\n\nTTAP-run_id: ([1-9][0-9]*)"
                         r"\nTTAP-attempt: ([1-9][0-9]*)\nTTAP-workflow_id: ([1-9][0-9]*)"
                         r"\nTTAP-artifact_id: ([1-9][0-9]*)", message)
    if not match:
        raise ValueError("Invalid weekly commit message")
    return dict(zip(("run_id", "attempt", "workflow_id", "artifact_id"), map(int, match.groups())))


def _json(client, method, path, payload=None):
    raw, _ = client._request(method, client._root + path, payload)
    result = json.loads(raw, object_pairs_hook=_unique,
                        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    if not isinstance(result, dict):
        raise ValueError("Invalid GitHub Git response")
    return result


def _entries(client, tree):
    data = _json(client, "GET", "/git/trees/" + tree + "?recursive=1")
    if data.get("sha") != tree or data.get("truncated") is not False or not isinstance(data.get("tree"), list):
        raise ValueError("Incomplete or incorrect Git tree")
    result, seen = {}, set()
    for entry in data["tree"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("Invalid Git tree entry")
        path = entry["path"]
        if path in seen or "\\" in path or any(part in ("", ".", "..") for part in path.split("/")):
            raise ValueError("Duplicate or unsafe Git tree path")
        seen.add(path)
        if (entry.get("type") not in ("blob", "tree", "commit") or not isinstance(entry.get("mode"), str)
                or not isinstance(entry.get("sha"), str) or not SHA.fullmatch(entry["sha"])):
            raise ValueError("Invalid Git tree object")
        if entry["type"] == "tree" and entry["mode"] != "040000":
            raise ValueError("Invalid Git directory mode")
        result[path] = (entry["mode"], entry["type"], entry["sha"])
    for path in result:
        parts = path.split("/")
        for index in range(1, len(parts)):
            parent = result.get("/".join(parts[:index]))
            if parent is None or parent[:2] != ("040000", "tree"):
                raise ValueError("Git tree has a missing or invalid parent directory")
    return result


def _blob(client, sha):
    data = _json(client, "GET", "/git/blobs/" + sha)
    if (data.get("sha") != sha or data.get("encoding") != "base64"
            or not isinstance(data.get("content"), str) or type(data.get("size")) is not int):
        raise ValueError("Invalid Git blob")
    try:
        content = base64.b64decode(data["content"].replace("\n", "").replace("\r", ""), validate=True)
    except ValueError as exc:
        raise ValueError("Invalid Git blob encoding") from exc
    if len(content) != data["size"] or len(content) > 64 * 1024 * 1024:
        raise ValueError("Invalid Git blob size")
    return content


def _main(client, expected):
    client._check_repository()
    ref = _json(client, "GET", "/git/ref/heads/main")
    obj = ref.get("object")
    if not isinstance(obj, dict) or obj.get("type") != "commit" or obj.get("sha") != expected:
        raise ValueError("Main changed since the producer run")


def _plan_delta(client, before, paths, inventory, historical):
    allowed_assets = CORE_UI_PATHS | HISTORICAL_PATHS | STALE
    if any(path.startswith(ASSETS) and (path not in allowed_assets or entry[1] == "tree")
           for path, entry in before.items()):
        raise ValueError("Unexpected existing public asset")
    if any(path in before and before[path][:2] != ("100644", "blob") for path in paths | STALE):
        raise ValueError("Unexpected existing file mode")
    # Keep separately admitted Reddit source files byte-identical to the base.
    protected = {path for path in HISTORICAL_PATHS if not path.startswith(ASSETS)} if historical else set()
    for path in protected:
        if path not in before or hashlib.sha256(_blob(client, before[path][2])).hexdigest() != inventory[path]["sha256"]:
            raise ValueError("Historical source differs from the approved base")
    return paths - protected, {path for path in STALE if path in before and path not in paths}


def _verify_delta(client, before, after, updates, deletions, contents):
    before_files = {path for path, entry in before.items() if entry[1] != "tree"}
    after_files = {path for path, entry in after.items() if entry[1] != "tree"}
    if after_files != (before_files | updates) - deletions:
        raise ValueError("Created tree contains unexpected or missing files")
    if any(after[path] != before[path] for path in before_files - updates - deletions):
        raise ValueError("Created tree changed unrelated files")
    mutable_dirs = {"/".join(path.split("/")[:index]) for path in updates | deletions
                    for index in range(1, len(path.split("/")))}
    unchanged_before = {path: entry for path, entry in before.items() if entry[1] == "tree" and path not in mutable_dirs}
    unchanged_after = {path: entry for path, entry in after.items() if entry[1] == "tree" and path not in mutable_dirs}
    if unchanged_before != unchanged_after:
        raise ValueError("Created tree changed an unrelated directory")
    for path in updates:
        if after[path][:2] != ("100644", "blob") or _blob(client, after[path][2]) != contents[path]:
            raise ValueError("Created tree differs from admitted data")
    if after == before:
        raise ValueError("Admitted data does not change the base tree")


def prepare_weekly_data_commit(client, *, base_sha, archive, archive_sha256, inventory, verify, producer,
                               historical=False):
    """Materialize and read back the admitted tree and remote commit object."""
    if not isinstance(base_sha, str) or not SHA.fullmatch(base_sha) or not callable(verify):
        raise ValueError("Invalid base or admission verifier")
    message = weekly_commit_message(producer)
    if verify() is not True:
        raise ValueError("Independent producer admission failed")
    verify_core_ui_archive(archive, trusted_archive_sha256=archive_sha256,
                           trusted_inventory=inventory, historical=historical)
    paths = CORE_UI_PATHS | (HISTORICAL_PATHS if historical else frozenset())
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        contents = {path: bundle.read(path) for path in paths}
    manifest = json.loads(contents[ASSETS + "run_manifest.json"], object_pairs_hook=_unique)
    generated = manifest.get("generated_at_utc")
    timestamp = parse_recovery_utc(generated)
    if not isinstance(generated, str) or not generated.endswith("Z"):
        raise ValueError("Invalid admitted manifest generation time")
    _main(client, base_sha)
    base = _json(client, "GET", "/git/commits/" + base_sha)
    tree = base.get("tree")
    if (base.get("sha") != base_sha or not isinstance(tree, dict) or not isinstance(tree.get("sha"), str)
            or not SHA.fullmatch(tree["sha"])):
        raise ValueError("Invalid base commit tree")
    before = _entries(client, tree["sha"])
    updates, deletions = _plan_delta(client, before, paths, inventory, historical)
    entries = []
    for path in sorted(updates):
        try:
            content = contents[path].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Admitted data is not UTF-8") from exc
        entries.append({"path": path, "mode": "100644", "type": "blob", "content": content})
    entries.extend({"path": path, "mode": "100644", "type": "blob", "sha": None} for path in sorted(deletions))
    if verify() is not True:
        raise ValueError("Producer admission changed before tree creation")
    created = _json(client, "POST", "/git/trees", {"base_tree": tree["sha"], "tree": entries})
    new_tree = created.get("sha")
    if not isinstance(new_tree, str) or not SHA.fullmatch(new_tree):
        raise ValueError("Invalid created tree identity")
    after = _entries(client, new_tree)
    _verify_delta(client, before, after, updates, deletions, contents)
    _main(client, base_sha)
    if verify() is not True:
        raise ValueError("Producer admission changed before commit creation")
    # Git commit metadata has second precision; source timestamps remain unchanged.
    git_date = timestamp.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    identity = dict(BOT, date=git_date)
    commit = _json(client, "POST", "/git/commits", {"message": message,
                   "tree": new_tree, "parents": [base_sha], "author": identity, "committer": identity})
    sha = commit.get("sha")
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        raise ValueError("Invalid created commit identity")
    remote = _json(client, "GET", "/git/commits/" + sha)
    remote_tree, parents = remote.get("tree"), remote.get("parents")
    if (remote.get("sha") != sha or not isinstance(remote_tree, dict) or remote_tree.get("sha") != new_tree
            or not isinstance(parents, list) or len(parents) != 1
            or not isinstance(parents[0], dict) or parents[0].get("sha") != base_sha
            or remote.get("message") != message):
        raise ValueError("Remote commit differs from admitted tree or base")
    for field in ("author", "committer"):
        person = remote.get(field)
        if (not isinstance(person, dict) or any(person.get(key) != identity[key] for key in ("name", "email"))
                or parse_recovery_utc(person.get("date")) != parse_recovery_utc(git_date)):
            raise ValueError("Remote commit identity is not deterministic")
    _main(client, base_sha)
    if verify() is not True:
        raise ValueError("Producer admission changed after commit creation")
    return {"sha": sha, "tree": new_tree}
