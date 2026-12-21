"""Reconcile a weekly data PR using an injected, authenticated GitHub client.

The caller owns exact-candidate admission and revalidates freshness in `verify`.
The client's create_branch must be atomic and fail if the ref already exists.
GitHub has no atomic PR creation guard on head SHA: an independent exact-head
admission check must fail closed if the branch changes concurrently.
"""

from scripts.weekly_publication_policy import publication_action


def publish_weekly_data(client, *, run_started_utc, candidate_sha, repository_id, verify):
    """Create or recover exactly one data PR without updating an existing branch."""
    if not callable(verify):
        raise TypeError("Candidate verification is required")

    def reconcile():
        snapshot = client.inventory()
        if not isinstance(snapshot, dict) or set(snapshot) != {"branches", "pull_requests"}:
            raise ValueError("Invalid authenticated publication snapshot")
        return publication_action(run_started_utc=run_started_utc, candidate_sha=candidate_sha,
                                  repository_id=repository_id, **snapshot)

    def require_verified():
        if verify() is not True:
            raise ValueError("Candidate verification did not pass")

    require_verified()
    action = reconcile()
    if action["action"] == "create_branch":
        try:
            client.create_branch_if_absent(action["branch"], candidate_sha)
        except OSError:
            # The write may have succeeded even when its response was lost.
            action = reconcile()
            if action["action"] == "create_branch":
                raise
        else:
            action = reconcile()
        if action["action"] == "create_branch":
            raise ValueError("Created branch is not visible")
    require_verified()
    if action["action"] == "create_pr":
        action = reconcile()
        if action["action"] == "reuse_pr":
            require_verified()
            action = reconcile()
            if action["action"] != "reuse_pr":
                raise ValueError("Weekly pull request changed before completion")
            return action
        if action["action"] != "create_pr":
            raise ValueError("Weekly branch changed before pull request creation")
        try:
            client.create_pull_request(action["branch"], "main")
        except OSError:
            # No blind retry: reuse only a matching PR found by fresh readback.
            action = reconcile()
            if action["action"] != "reuse_pr":
                raise
        else:
            action = reconcile()
        if action["action"] != "reuse_pr":
            raise ValueError("Created pull request is not visible")
    require_verified()
    action = reconcile()
    if action["action"] != "reuse_pr":
        raise ValueError("Publication has no reconciled pull request")
    return action
