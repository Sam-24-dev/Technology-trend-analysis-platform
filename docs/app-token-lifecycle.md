# Publisher installation token compatibility

Treat tokens as opaque, nonempty, printable ASCII HTTP credentials. Do not parse
their JWT, require a prefix, or impose the old 255-character limit. No GitHub
maximum justifies a new 4096-character application limit. Reject whitespace,
controls, newlines and non-ASCII bytes before headers or single-line outputs.
Escape percent signs in the Actions masking command; preserve the actual token.

`mint()` retains exact permissions, repository identity, selected scope and
expiration checks. If a response includes repositories, validate them; regardless,
authenticate `GET /installation/repositories` and require exactly the expected
repository. Absence of the response field alone is not evidence of broad access.
The diagnostic must still mint without repository narrowing to detect an
installation configured for additional repositories. Production keeps narrowing.

Ownership: mint revokes a known safe token on post-issuance validation failure;
mintAndEmit revokes on output failure. After successful output, the publishing
job owns the token and revokes it in an always-run final step after use through
`node scripts/weekly_app_token.cjs --revoke` (`TTAP_PUBLISH_TOKEN` environment).
The diagnostic revokes only its successfully returned token. Cleanup failure
fails closed without disclosing credentials. Unreceived responses, invalid unsafe
token bytes, killed runners or forced termination cannot guarantee revocation;
GitHub's one-hour expiration remains the fallback, not an immediate-cleanup claim.

Delivery order: review and merge this product-only correction first. Then update
the diagnostic's trusted main SHA to that exact approved integration commit in
a separately reviewed diagnostic change. Keep its SHA guard; do not check out
unreviewed PR code with the App key. Local diagnostic integration may use a
temporary synthetic copy of the corrected helper, never a real private key.
No operational extraction, publication or activation is part of this patch.

References: [GitHub token format notice](https://github.blog/changelog/2026-04-24-notice-about-upcoming-new-format-for-github-app-installation-tokens/),
[token creation](https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app),
[token revocation](https://docs.github.com/en/rest/apps/installations#revoke-an-installation-access-token).

A failed final revocation marks the job failed with a sanitized cleanup-specific
message; it does not undo an already created PR. Recovery discovery recognizes an
existing matching PR and performs no publication write, while interrupted creation
is reconciled against authenticated original-candidate evidence before any retry.
Do not delete a valid branch or create a replacement PR to repair token cleanup.
