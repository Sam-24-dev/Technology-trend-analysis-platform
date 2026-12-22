# Weekly PR admission policy

The required check must be the always-running `Weekly recovery PR policy` job,
not the conditionally skipped `Verify weekly recovery head` job or a manually
created check run. Configure its expected source as GitHub Actions only after
testing the real ruleset behavior. This document does not activate any policy.

## Routes

- `data/weekly-recovery-YYYY-MM-DD`: same-repository PR, successful independent
  weekly admission, exact event/live HEAD and current main binding.
- Ordinary code PR: admission must be inapplicable; no additions, modifications,
  deletions or rename origins in `datos/` or `frontend/assets/data/`.
- Deliberate data maintenance: a same-repository branch beginning with
  `maintenance/public-data-`, authored by `Sam-24-dev` and triggered by that owner.
  This explicit route permits data changes, not automatic weekly publication.
  The owner must review the diff and manually merge; normal CI still applies.
  Maintainers must not use this route to bypass weekly artifact admission.

The gate fails closed on incomplete or duplicate file inventories, malformed
paths, stale events, changed PR identity and another open main PR associated
with the same HEAD. Files are paginated, then the live PR binding and current
main are read again. These checks detect observed races; REST reads are not an
atomic transaction and cannot exclude a change immediately after the final read.

## Operational acceptance before activation

After integration, test opened, synchronized and reopened PRs, ordinary code,
owner maintenance, rejected data edits, failed/cancelled/skipped weekly admission,
HEAD replacement and two distinct PRs sharing one SHA. Verify the merge box,
not only the REST list of successful checks. Checks are commit-scoped; the
shared-SHA case is not certified by local fixtures or this PR's base-code CI.

Use two independent main rulesets: an update restriction with only the owner's
admin role allowed through PRs, and a non-bypassed PR/checks ruleset. The publisher
App must have no bypass on either. Its Contents:write token can otherwise call
the merge API; absence of a merge call in our code is not technical prevention.
Test both direct-update and merge denial using the App before activation.

Keep ETL disabled and `TTAP_RECOVERY_ENABLED` unset until acceptance. Roll back
by disabling recovery/ETL and reverting this workflow/test change through a PR;
do not weaken required checks to accommodate a failed weekly package.
