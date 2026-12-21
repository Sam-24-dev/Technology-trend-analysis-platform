"""Check the actual Flutter web output before publishing it to Pages."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _load_dependencies():
    from base_etl import _reject_linked_output
    from scripts.check_etl_run_admission import _unique
    from scripts.check_published_recovery import check_published_recovery
    return _reject_linked_output, _unique, check_published_recovery


_reject_linked_output, _unique, check_published_recovery = _load_dependencies()


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("An Actions runner context is required")
    raw = os.environ.get("TTAP_ADMITTED_INVENTORY", "")
    if not raw or len(raw) > 32768:
        raise ValueError("Missing or oversized admitted inventory")
    inventory = json.loads(raw, object_pairs_hook=_unique,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    root = _reject_linked_output(ROOT / "frontend/build/web").resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Flutter web output is unavailable")

    def transport(path):
        if (not isinstance(path, str) or not path.startswith(("assets/data/", "assets/assets/data/"))
                or ".." in path or "\\" in path):
            raise ValueError("Unsafe staged asset path")
        target = _reject_linked_output(root / path)
        if not target.exists():
            return 404, b""
        target = target.resolve(strict=True)
        if not target.is_relative_to(root) or not target.is_file() or target.stat().st_size > 8 * 1024 * 1024:
            raise ValueError("Invalid staged public asset")
        return 200, target.read_bytes()

    return check_published_recovery(transport, trusted_inventory=inventory)


if __name__ == "__main__":
    main()
