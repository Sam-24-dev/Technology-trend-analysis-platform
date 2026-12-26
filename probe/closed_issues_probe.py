"""Read-only diagnostic: what does search/issues return for the ETL's own queries?

Uses the ETL's request headers, repositories and base URL. Prints only public
counts, item kinds, HTTP status and permission headers; never the token.
"""

import json
import sys
import time

import requests

sys.path.insert(0, "backend")
from config.settings import FRAMEWORK_REPOS, GITHUB_API_BASE, GITHUB_HEADERS  # noqa: E402

WINDOW = "2025-12-26..2026-12-26"
QUERIES = {
    "issue_closed": "repo:{r} is:issue closed:{w}",
    "pr_closed": "repo:{r} is:pr closed:{w}",
    "pr_merged": "repo:{r} is:pr is:merged merged:{w}",
    "any_closed": "repo:{r} closed:{w}",
    "issue_all": "repo:{r} is:issue",
    "pr_all": "repo:{r} is:pr",
}
GRAPHQL = "query($q: String!) { search(type: ISSUE, query: $q, first: 1) { issueCount nodes { __typename } } }"


def describe(item):
    pull = item.get("pull_request")
    return {
        "kind": "pull_request" if pull is not None else "issue",
        "state": item.get("state"),
        "closed_at": item.get("closed_at"),
        "merged_at": (pull or {}).get("merged_at"),
        "repo": str(item.get("repository_url", "")).split("/repos/")[-1],
    }


def send(call):
    for _ in range(4):
        time.sleep(2.5)
        response = call()
        if response.status_code not in (403, 429):
            return response
        reset = int(response.headers.get("X-RateLimit-Reset", 0)) - int(time.time())
        time.sleep(min(max(int(response.headers.get("Retry-After", 0)), reset, 5), 90))
    return response


def rest(label, name, query, per_page):
    response = send(lambda: requests.get(f"{GITHUB_API_BASE}/search/issues", headers=GITHUB_HEADERS,
                                         params={"q": query, "per_page": per_page}, timeout=30))
    body = response.json()
    items = body.get("items") or []
    kinds = [describe(item)["kind"] for item in items]
    print("RESULT " + json.dumps({
        "variant": label, "api": "rest", "name": name, "query": query, "per_page": per_page,
        "status": response.status_code, "total_count": body.get("total_count"),
        "incomplete_results": body.get("incomplete_results"), "items": len(items),
        "issues_in_sample": kinds.count("issue"), "pulls_in_sample": kinds.count("pull_request"),
        "first": describe(items[0]) if items else None,
        "message": body.get("message"), "errors": body.get("errors"),
        "accepted_permissions": response.headers.get("x-accepted-github-permissions"),
        "api_version": response.headers.get("x-github-api-version-selected"),
    }, sort_keys=True))


def graphql(label, name, query):
    response = send(lambda: requests.post(f"{GITHUB_API_BASE}/graphql", headers=GITHUB_HEADERS,
                                          json={"query": GRAPHQL, "variables": {"q": query}}, timeout=30))
    body = response.json()
    search = (body.get("data") or {}).get("search") or {}
    print("RESULT " + json.dumps({
        "variant": label, "api": "graphql", "name": name, "query": query, "status": response.status_code,
        "total_count": search.get("issueCount"),
        "first_type": [node.get("__typename") for node in search.get("nodes") or []],
        "errors": [error.get("message") for error in body.get("errors") or []],
    }, sort_keys=True))


def main(label):
    if "Authorization" not in GITHUB_HEADERS:
        raise SystemExit("job token missing")
    for repo in FRAMEWORK_REPOS.values():
        for name, template in QUERIES.items():
            rest(label, name, template.format(r=repo, w=WINDOW), 1)
        for name in ("issue_closed", "pr_closed"):
            query = QUERIES[name].format(r=repo, w=WINDOW)
            rest(label, name, query, 100)
            graphql(label, name, query)


if __name__ == "__main__":
    main(sys.argv[1])
