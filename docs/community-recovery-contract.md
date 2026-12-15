# Community recovery contract (PR 1, inactive)

This is a Python-only opt-in to `generate_manifest_from_final_bridges(recovery=...)`.
The CLI, workflows, scheduler, default three-source path, and v1 score engine are
unchanged. No environment flag or user-supplied date enables recovery.

A current package retains its receipt's original UTC source date as identity.
Eligibility uses the real execution clock and the inclusive 192-hour age limit;
crossing midnight does not re-date the package or promote expired history.

## Inputs and trust boundary

- `community_state`: exactly `current`, `historical`, or `unavailable`.
- `canonical_summaries`: the nine required GitHub/Stack Overflow summaries from
  the trusted current-run quality stage, with original canonical UTC timestamps,
  row counts and `pass` status. This is not an untrusted HTTP/CLI input.
- `archive`: required for current/historical Reddit; forbidden for unavailable.
  The trusted caller must obtain its commit identity and exact SHA-256 map from
  an independently verified immutable Git/artifact snapshot. Hashing the mutable
  files under inspection to construct that map does NOT establish provenance.
  PR 1 does not resolve Git refs, download artifacts, or authenticate that caller.
  Synthetic tests supply a separately frozen fixture snapshot, not real evidence.
- `clock`: optional in-process callable for deterministic tests; production uses
  `datetime.now(timezone.utc)`. Do not supply a package/manifest date as the clock.

The archive binds the receipt, both CSVs, and all three canonical JSON bridges.
The intersection bridge has its own trusted digest; its identity cannot be
inferred from the receipt. Missing/contradictory evidence raises, never silently
turns into `unavailable`. Historical integrity inspection alone grants no trust.
An unverified real archive must remain unavailable until independently pinned.

## Output and safety

Recovery emits manifest 1.1.0 with explicit `community_status`,
`historical_datasets`, and `trend_score_status=blocked_recovery`. Only current
datasets enter `dataset_summaries`; historical Reddit/intersection timestamps
remain original and do not enter `available_sources`. Core counts are checked
against canonical CSV bytes. No mtime fallback, extraction, re-dating, data
copying, source restoration, score calculation, or historical partition writes
occurs. Future/invalid/duplicate core timestamps and age >192 hours block.

Version 1.1.0 is reserved for recovery even if all recovery fields are removed.
Recovery fields on another version are contradictory; unrelated versions without
those fields retain legacy semantics. Recovery always uses warning quality and
degraded mode, passing current datasets, and coherent canonical totals. Its time
window is exactly oldest-current-update to execution time, excluding history.
JSON Schema enforces structure; cross-field count arithmetic and timestamp
comparisons additionally require the Python semantic validator. Do not use a
Schema-only pass as publication authority.

## Operational gate deferred to PR 3

The recovery manifest rejects Trend Score v1 input and never advertises a new
v1 result, even with current Reddit. It does not preserve an unauthenticated old
score as current. The existing v1 engine remains usable only on the legacy path.
Future workflow integration MUST skip v1 calculation in recovery and publish
only the explicit current dataset allowlist and separately authenticated
historical assets. Blind staging of the workspace or treating the new manifest
as authorization for unrelated outputs is forbidden. Existing artifact/deploy
gates still need coordinated changes; PR 1 alone cannot recover production.

Frontend interpretation and current/historical score display belong to PR 2;
workflow activation, artifact admission and output allowlisting belong to PR 3.
No real historical archive was certified by these synthetic tests.

Shared freshness constants, timestamp parsing and source checks live in
`backend/quality/source_freshness.py`. The freshness CLI re-exports them;
backend manifest validation does not import the `scripts` package. Direct
`python backend/generate_run_manifest.py` execution remains supported without
adding the repository root to `PYTHONPATH`, including legacy validation.
