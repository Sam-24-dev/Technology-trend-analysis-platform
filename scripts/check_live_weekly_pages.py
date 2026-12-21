"""Verify the public Pages bytes against a previously admitted inventory."""

import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _load_dependencies():
    from scripts.check_etl_run_admission import _unique
    from scripts.check_published_recovery import check_published_recovery
    from scripts.github_weekly_client import REPOSITORY, GitHubWeeklyClient
    from scripts.prepare_weekly_data_commit import SHA, _main
    from scripts.run_weekly_aggregate import _positive_env
    return _unique, check_published_recovery, REPOSITORY, GitHubWeeklyClient, SHA, _main, _positive_env


_unique, check_published_recovery, REPOSITORY, GitHubWeeklyClient, SHA, _main, _positive_env = _load_dependencies()
PAGES = "https://sam-24-dev.github.io/Technology-trend-analysis-platform/"
MAX_ASSET = 8 * 1024 * 1024


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY:
        raise ValueError("Unexpected Pages verification context")
    sha = os.environ.get("TTAP_MERGE_SHA", "")
    if not SHA.fullmatch(sha):
        raise ValueError("Invalid merged commit identity")
    raw = os.environ.get("TTAP_ADMITTED_INVENTORY", "")
    if not raw or len(raw) > 32768:
        raise ValueError("Missing or oversized admitted inventory")
    inventory = json.loads(raw, object_pairs_hook=_unique,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    client = GitHubWeeklyClient(repository=REPOSITORY, repository_id=_positive_env("GITHUB_REPOSITORY_ID"),
                                token=os.environ.get("GITHUB_TOKEN", ""))
    _main(client, sha)
    session = requests.Session()
    session.trust_env = False

    def transport(path):
        if (not isinstance(path, str) or not path.startswith(("assets/data/", "assets/assets/data/"))
                or ".." in path or "\\" in path or "?" in path or "#" in path or "%" in path):
            raise ValueError("Unsafe public asset path")
        try:
            response = session.get(PAGES + path, timeout=30, allow_redirects=False, stream=True)
            try:
                data, size = [], 0
                for chunk in response.iter_content(chunk_size=65536):
                    size += len(chunk)
                    if size > MAX_ASSET:
                        raise ValueError("Public asset exceeds size limit")
                    data.append(chunk)
                return response.status_code, b"".join(data)
            finally:
                response.close()
        except requests.exceptions.RequestException:
            raise OSError("Public Pages request failed") from None

    try:
        for attempt in range(12):
            _main(client, sha)
            try:
                result = check_published_recovery(transport, trusted_inventory=inventory)
                _main(client, sha)
                return result
            except (ValueError, OSError):
                if attempt == 11:
                    raise
                time.sleep(10)
    finally:
        session.close()


if __name__ == "__main__":
    main()
