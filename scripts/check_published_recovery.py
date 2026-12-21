"""Verify deployed recovery bytes using a caller-supplied HTTPS transport.

The caller authenticates deployment identity and supplies an independent
inventory. This module does not perform deployment or contact a service.
"""

import hashlib
import json

from config.run_manifest_public_contract import validate_public_run_manifest
from quality.source_freshness import check_recovery_core_freshness
from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS

from scripts.check_etl_run_admission import _unique

ROOTS = ("assets/assets/data/", "assets/data/")
BLOCKED = {"trend_score_history.json", "technology_profiles.json", "trend_score.csv"}
REDDIT_JSON = {"reddit_sentimiento_public.json", "reddit_temas_history.json",
               "reddit_interseccion_history.json"}
REDDIT_CSV = {"reddit_sentimiento_frameworks.csv", "reddit_temas_emergentes.csv",
              "interseccion_github_reddit.csv"}


def check_published_recovery(transport, *, trusted_inventory, clock=None):
    """Verify manifest, current assets and absence of incompatible old assets."""
    if not callable(transport):
        raise TypeError("A public read transport is required")
    if (not isinstance(trusted_inventory, dict)
            or set(trusted_inventory) not in (CORE_UI_PATHS, CORE_UI_PATHS | HISTORICAL_PATHS)):
        raise ValueError("Independent bundle inventory is required")
    public = {}
    for path, entry in trusted_inventory.items():
        if (not isinstance(entry, dict) or set(entry) != {"size", "sha256"}
                or type(entry["size"]) is not int or entry["size"] < 0
                or not isinstance(entry["sha256"], str) or len(entry["sha256"]) != 64
                or any(ch not in "0123456789abcdef" for ch in entry["sha256"])):
            raise ValueError("Invalid independent bundle inventory")
        if path.startswith("frontend/assets/data/"):
            public[path.removeprefix("frontend/assets/data/")] = entry
    if "run_manifest.json" not in public:
        raise ValueError("Recovery manifest is absent")
    manifest = None
    for root in ROOTS:
        for name, entry in public.items():
            status, body = transport(root + name)
            if (type(status) is not int or status != 200 or not isinstance(body, bytes)
                    or len(body) != entry["size"] or hashlib.sha256(body).hexdigest() != entry["sha256"]):
                raise ValueError("Published asset differs from admitted bundle: " + name)
            if name == "run_manifest.json":
                def invalid_constant(_value):
                    raise ValueError("Invalid manifest constant")
                payload = json.loads(body, object_pairs_hook=_unique, parse_constant=invalid_constant)
                valid, _ = validate_public_run_manifest(payload)
                if not valid or payload.get("trend_score_status") != "blocked_recovery":
                    raise ValueError("Published recovery manifest is invalid")
                if payload.get("community_status") != ("historical" if set(trusted_inventory) != CORE_UI_PATHS
                                                        else "unavailable"):
                    raise ValueError("Published community status differs from admitted bundle")
                check_recovery_core_freshness(payload["dataset_summaries"], clock=clock)
                manifest = payload
        forbidden = BLOCKED | REDDIT_CSV | (REDDIT_JSON if manifest["community_status"] == "unavailable" else set())
        for name in forbidden:
            status, _ = transport(root + name)
            if type(status) is not int or status not in (404, 410):
                raise ValueError("Incompatible asset remains published: " + name)
    return manifest
