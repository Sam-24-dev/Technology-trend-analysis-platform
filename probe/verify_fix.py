"""Run the fixed strict search counter with the job token. Public counts only."""

import sys
import time

sys.path.insert(0, "backend")
import github_etl  # noqa: E402
from config.settings import FRAMEWORK_REPOS  # noqa: E402
from exceptions import ETLExtractionError  # noqa: E402

WINDOW = "2025-12-26..2026-12-26"
etl = github_etl.GitHubETL(strict_recovery=True)
for repo in FRAMEWORK_REPOS.values():
    for name, query in (("closed_issues", f"repo:{repo} is:issue closed:{WINDOW}"),
                        ("merged_prs", f"repo:{repo} is:pr is:merged merged:{WINDOW}")):
        time.sleep(3)
        try:
            print("FIX", sys.argv[1], repo, name, etl._count_search_items(query))
        except ETLExtractionError as exc:
            print("FIX", sys.argv[1], repo, name, "REJECTED", exc)
