"""Self-contained legacy assets, never copied from the published checkout."""

from unittest.mock import patch

import export_history_json


def legacy_bridge_assets(root):
    """Use the real exporter with an empty synthetic source and a fixed clock."""
    with patch.object(export_history_json, "_utc_now_iso", return_value="2026-12-13T10:00:00Z"):
        export_history_json.export_bridge_assets(root)
    return root / "frontend" / "assets" / "data"
