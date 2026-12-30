# Weekly recovery operations

This document describes the proposed workflow, not an active production
recovery. Keep **ETL Weekly Data Refresh** disabled until the final candidate,
the repository rules and the first controlled run are independently approved.

## Data path

The weekly workflow schedules Monday at 08:17 UTC and supports manual dispatch.
Its source jobs refuse a dispatch on a ref other than `main`. This guard is not
an access-control boundary against an actor who can modify the dispatched
workflow itself; the boundary for credentials is the environment configuration
described under [Credential environments](#credential-environments).
GitHub and Stack Overflow extraction are mandatory; no current Reddit source
job runs. The authenticated base commit supplies historical Reddit only when
its independently pinned receipt, source files and three bridges validate.
A missing receipt means unavailable; a presented but incomplete or invalid
package fails closed. Original timestamps are preserved, and Trend Score
remains blocked during recovery. Real Actions and Pages acceptance is pending.

The source jobs publish exact-attempt artifacts and evidence. Aggregation
revalidates both sources and generates a recovery bundle. The publisher
reconstructs and revalidates the bundle, prepares a data-only Git commit, and
creates or recovers one weekly branch and pull request. It does not push to
`main` or enable auto-merge. The commit's run and artifact identifiers are
lookup pointers only, never provenance by themselves.

Before building a candidate, the publisher reads the weekly branch and PR
inventory. A candidate from an earlier run/attempt is recovered only after
reconstructing its authenticated original artifacts and verifying its exact
commit, parent, tree, current main, original timestamps and current freshness.
No existing ref is replaced. Unsuccessful original attempts are eligible only
when GitHub, Stack Overflow and aggregate jobs succeeded, Reddit was skipped,
and the original publisher alone failed, timed out or was cancelled. Normal
deployment admission remains strict unless this explicit recovery mode is used.

`Weekly Publication Recovery` checks after producer completion and hourly at
minute 47. It performs no extraction and is disabled by default until
`TTAP_RECOVERY_ENABLED` is explicitly set to `true`. Matching existing PRs are
no work, including closed/merged PRs; they are never reopened. Transport errors
have three bounded attempts, each reconciling state. An interrupted controller
can be retried by the next hourly event, within the original eligible window.
Expired, incomplete, altered, foreign-week or main-diverged candidates stop
with an error instead of being overwritten. A PR left open from a prior week
still needs owner resolution; recovery does not merge or supersede it.

The `Weekly recovery admission` check is published for the exact PR head. A
repository rule must make that check required for weekly data branches; a
missing, cancelled or failed check must block merge. Configure the rule so it
does not prevent unrelated pull requests from satisfying their own checks.
The check waits up to ten minutes for the exact producer attempt to complete;
an unsuccessful attempt is accepted only through the explicit failed-publisher
recovery contract above. All other failures remain closed.
GitHub checks are attached to a commit SHA, not uniquely to a pull request.
Do not satisfy the weekly required check with a generic success from another
branch: two PRs can share a SHA. The exact repository rule and its effect on
unrelated PRs must be established before activation; an unsafe conditional
"not applicable" shortcut must not be used as a substitute.

After the owner manually squash-merges the admitted PR, deployment checks the
exact merge, data tree, source artifacts and current freshness again. It checks
the generated public assets before publication, then verifies the served
manifest and assets. These operations are not an atomic transaction: a main
branch change or Pages propagation delay can still make a run fail, including
after deployment. Do not treat a failed verification as a successful recovery.

## One-time configuration after separate authorization

1. Create and install a repository-scoped GitHub App, granting only repository
   Contents: write and Pull requests: write, plus GitHub's mandatory Metadata:
   read. The workflow's own token separately uses Actions: read and Contents:
   read. The admission workflow additionally needs Checks: write.
2. Configure `TTAP_APP_ID` and `TTAP_APP_INSTALLATION_ID` as repository
   variables, and the two secrets as described under
   [Credential environments](#credential-environments). Never print the private
   key or installation token. The token request is restricted to this
   repository and expires automatically.
3. Require the exact-head `Weekly recovery admission` check and the existing
   applicable CI checks for weekly PRs. Do not disable existing protections.
4. Confirm Pages configuration and that the repository remains public. Standard
   public-repository GitHub-hosted runners are free, but artifact storage uses
   an account allowance and can have costs; the three artifacts currently have
   nine-day retention. Confirm a zero-cost operational arrangement without
   inspecting private billing unless the owner separately authorizes it.

## Credential environments

| Environment | Secret | Jobs that declare it |
| --- | --- | --- |
| `stackoverflow-extraction` | `STACKOVERFLOW_KEY` | ETL `job_stackoverflow`, probe `stackoverflow` |
| `weekly-publication` | `TTAP_APP_PRIVATE_KEY` | ETL `job_publish`, recovery `recover`, probe `publisher` |

Declaring `environment:` in a workflow does not protect anything by itself.
GitHub creates a missing environment with no rules, and a job whose environment
lacks a secret silently receives a repository secret of the same name. A
repository secret also stays readable by any workflow on any branch until it is
deleted. Configure in this order; each step leaves the workflows working.

1. Before merging the workflow change, create both environments under
   *Settings > Environments*. In each, set *Deployment branches and tags* to
   *Selected branches and tags* with a single rule of ref type **Branch** and
   name `main`. Add no tag rule, required reviewer or wait timer, and disable
   administrator bypass.
2. Add each secret to its environment. Secrets cannot be read back, and Stack
   Apps does not display a new API key again: take the Stack Overflow key from
   your password manager or generate another one in Stack Apps. Generate a new private
   key for the GitHub App instead of reusing the stored one.
3. Check names and branch rules, which exposes no values:
   `gh api repos/OWNER/REPO/environments/NAME/secrets` and
   `gh api repos/OWNER/REPO/environments/NAME/deployment-branch-policies`.
4. Merge the workflow change, only while no `data/weekly-recovery-*` pull
   request is open: moving `main` would make that pull request fail deployment.
5. Delete the repository secrets `STACKOVERFLOW_KEY` and
   `TTAP_APP_PRIVATE_KEY`; keep the environment secrets. An environment secret
   takes precedence, so the copies add no recovery, and while they exist a probe
   result could come from them. This revokes nothing.
6. Run the credential probe and follow *Credential probe* below before revoking
   any GitHub App private key.

Environment rules are evaluated against `main` for `pull_request_target`, so no
workflow triggered by a pull request may declare these environments.
`tests/test_workflow_secret_boundaries.py` pins which jobs may declare them; it
cannot observe the repository settings.

## Credential probe

`credential_probe.yml` checks both environment secrets without an extraction and
with the ETL workflow disabled. It starts only by hand, for the repository owner,
on `main`: `gh workflow run credential_probe.yml --ref main`. It sends GET
requests only, without retries, and leaves two environment deployment records.

- **Publisher App key.** A two-minute JWT reads the App and its installation on
  this repository, and the log shows the key's public SHA-256 fingerprint. It
  requires an RSA key of at least 2048 bits, like the publisher. No installation
  token is created, so the selected repository list and token issuance are not
  checked here; the publisher checks both and fails closed.
- **Stack Overflow key.** One `/2.3/info` call that the API must accept with the
  key and answer with the daily quota of a keyed request. An invalid key is
  rejected (`bad_parameter`). It does not show which key this is: the quota is
  shared by IP across applications. After a throttle (`error_id` 502) the result
  says nothing about the key. Stack Exchange asks to query `/info` at most once
  an hour, so leave that long between runs.

A `PASS` proves authentication only. The publication path is proven by a real
weekly cycle: token issuance, data pull request, admission, merge and deploy.

### Revoking an App private key

Revocation is irreversible and separate from deleting secrets. Before it, write
down for every key listed under *Private keys*: fingerprint, date added, and who
holds it (environment secret, repository secret, a file on a computer, another
workflow or service). Take the current fingerprint only from a `Result: PASS`.

- The `PASS` shows the newly generated key: revoke the key it replaces, after
  confirming that nothing else signs with it. Then run the probe again.
- It shows an older key, even if it is the only one listed: generate a new key,
  set it as the environment secret, run the probe, and only then revoke.
- A listed key has an unknown origin or consumer: revoke nothing until you have
  identified it.
- The App check fails: revoke nothing and read the reason. If the key is the
  cause, set the environment secret from a newly generated key.

## Acceptance and recovery

- Validate real Actions source and aggregate ZIPs, Unix modes, job logs,
  artifact IDs/digests, App token scope and exact-head checks before activation.
  Synthetic fixtures alone do not prove provider compatibility.
- Run full Ubuntu and Windows tests with the lockfile and verify the generated
  Flutter web assets. `weekly_recovery_windows.yml` prepares the Windows run
  with the earlier diagnostic's constrained `PSModulePath` and isolated module
  cache; this new workflow has not yet been executed remotely.
- Test retries, lost responses, existing weekly branches, an older open PR,
  expired artifacts and stale data. Never overwrite a branch or bypass checks.
- After separate approval, enable the workflow and start one controlled run.
  Review the single data PR and its exact-head checks, merge it manually, and
  verify the deploy and Pages freshness before claiming production recovery.
- If any step fails, keep or restore the weekly workflow to disabled, do not
  merge or rerun blindly, preserve the run and PR evidence, and diagnose the
  failed stage. If Pages was already published incorrectly, a rollback requires
  a separately reviewed, authorized deployment of known-good data; this
  workflow does not automatically roll back production.

## Weekly watchdog
`weekly_watchdog.yml` keeps one owner-assigned issue per week and writes only issues. It closes one only when the
served manifest matches `main` and the last merged data PR has a successful deploy.
Listings follow GitHub's `next` links, up to 1000 items. What it cannot read completely fails the run: no issue, only
the failed-run e-mail.
- Activate after merge, with the ETL still disabled and before Monday 08:17 UTC: set the variable
  `TTAP_WATCHDOG_ENABLED=true`, then `gh workflow run weekly_watchdog.yml --ref main`. Expect an `etl_disabled` issue
  and its e-mail; enable the ETL, run it again, expect the issue to close. No e-mail: fix notification settings first.
- It cannot report its own silence: GitHub delays or drops schedules and disables them after 60 idle days. With no
  data PR by Tuesday, check `gh run list --workflow weekly_watchdog.yml`. Closing an issue by hand mutes its repeats.

## Trusted code before admission

Both privileged workflows resolve a pre-merge code SHA before any checkout or
installation, using authenticated live repository, PR and main identities.
Opened/reopened/synchronize events require the current base; closed merged
events require the exact current squash and select its verified original parent.
Neither `github.sha` nor `github.workflow_sha` substitutes for that parent.
Only after admission may deployment check out the exact admitted merge. Stale,
foreign, changed or non-squash identities fail closed without checkout.