"""Read independently pinned Reddit history from the authenticated base tree."""

import hashlib
import tempfile
from pathlib import Path

from base_etl import _reject_linked_output
from quality.community_recovery import _community_summaries
from quality.source_freshness import recovery_execution_time
from quality.weekly_artifact_integrity import HISTORICAL_PATHS
from scripts.prepare_weekly_data_commit import SHA, _blob, _entries, _json


def load_base_historical(client, base_sha, *, output_root, clock=None):
    """Use the immutable base commit, never the weekly artifact, as evidence.

    A missing receipt means no historical package was presented. A present but
    incomplete or inconsistent package is an error, not an unavailable state.
    """
    if not isinstance(base_sha, str) or not SHA.fullmatch(base_sha):
        raise ValueError("Invalid historical base commit")
    root = _reject_linked_output(output_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Historical output root is unavailable")
    client._check_repository()
    commit = _json(client, "GET", "/git/commits/" + base_sha)
    tree = commit.get("tree")
    if (commit.get("sha") != base_sha or not isinstance(tree, dict)
            or not isinstance(tree.get("sha"), str) or not SHA.fullmatch(tree["sha"])):
        raise ValueError("Historical base commit identity differs")
    entries = _entries(client, tree["sha"])
    receipt = "datos/source_packages/reddit/receipt.json"
    if receipt not in entries:
        return None, None
    if any(path not in entries or entries[path][:2] != ("100644", "blob") for path in HISTORICAL_PATHS):
        raise ValueError("Presented historical package is incomplete or unsafe")
    output = Path(tempfile.mkdtemp(prefix="ttap-historical-", dir=root))
    hashes = {}
    for name in sorted(HISTORICAL_PATHS):
        data = _blob(client, entries[name][2])
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    proof = {"git_commit": base_sha, "sha256": hashes}
    _community_summaries(output, "historical", proof, recovery_execution_time(clock))
    return output, proof
