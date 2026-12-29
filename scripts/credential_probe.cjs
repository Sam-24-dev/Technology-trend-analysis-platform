/* Read-only check of the two environment credentials: GET requests only, no retries. */
const crypto = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');

const REPOSITORY = 'Sam-24-dev/Technology-trend-analysis-platform';
const OWNER = 'Sam-24-dev';
const APP_SLUG = 'ttap-weekly-publisher';
const PERMISSIONS = { contents: 'write', metadata: 'read', pull_requests: 'write' };
const KEYED_QUOTA = 10000;

// Messages are fixed text plus numbers, so they are safe to print in a public log.
class ProbeError extends Error {}

function check(condition, reason) {
  if (!condition) throw new ProbeError(reason);
}

// Errors and response bodies can echo the URL or a header: neither is ever rethrown or printed.
async function get(fetcher, url, headers) {
  let response;
  try {
    response = await fetcher(url, { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(30000), headers });
  } catch (_) {
    throw new ProbeError('request failed (network, timeout or redirect): inconclusive');
  }
  let body = null;
  try { body = await response.json(); } catch (_) { /* not JSON */ }
  return { status: Number(response.status), body };
}

async function checkApp({ appId, installationId, privateKey, now, fetcher, log }) {
  const positive = value => /^[1-9][0-9]*$/.test(value ?? '');
  check(positive(appId) && positive(installationId), 'TTAP_APP_ID or TTAP_APP_INSTALLATION_ID is missing or invalid');
  check(privateKey, 'TTAP_APP_PRIVATE_KEY is empty');
  let key;
  try { key = crypto.createPrivateKey(privateKey); } catch (_) {
    throw new ProbeError('TTAP_APP_PRIVATE_KEY is not a readable private key');
  }
  // Same minimum the publisher enforces before it signs.
  check(key.asymmetricKeyType === 'rsa' && key.asymmetricKeyDetails.modulusLength >= 2048,
    'TTAP_APP_PRIVATE_KEY is not an RSA key of at least 2048 bits');
  // Same value GitHub lists for each key in the App settings; it derives from the public half only.
  const spki = crypto.createPublicKey(key).export({ type: 'spki', format: 'der' });
  log('Private key fingerprint: SHA256:' + crypto.createHash('sha256').update(spki).digest('base64'));

  const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const signed = `${encode({ alg: 'RS256', typ: 'JWT' })}.${encode({ iat: now - 60, exp: now + 60, iss: appId })}`;
  const jwt = `${signed}.${crypto.sign('RSA-SHA256', Buffer.from(signed), key).toString('base64url')}`;
  const read = async route => {
    const { status, body } = await get(fetcher, 'https://api.github.com' + route, {
      Authorization: `Bearer ${jwt}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' });
    check(status === 200 && body !== null, `GitHub refused GET ${route} (HTTP ${status})`);
    return body;
  };

  const app = await read('/app');
  check(app.id === Number(appId) && app.slug === APP_SLUG && app.owner?.login === OWNER, 'unexpected App identity');
  check(isDeepStrictEqual(app.permissions, PERMISSIONS), 'unexpected App permissions');
  check(app.installations_count === 1, 'the App must have exactly one installation');
  log('App identity and permissions: PASS');

  const installation = await read(`/repos/${REPOSITORY}/installation`);
  check(installation.id === Number(installationId) && installation.app_id === app.id
    && installation.account?.login === OWNER, 'unexpected installation identity');
  check(installation.repository_selection === 'selected' && installation.suspended_at === null,
    'the installation is suspended or covers all repositories');
  check(isDeepStrictEqual(installation.permissions, PERMISSIONS), 'unexpected installation permissions');
  log('Installation on this repository and its permissions: PASS');
  log('Not checked: the list of selected repositories and token issuance, which need an installation token.');
}

async function checkStackOverflow({ key, fetcher, log }) {
  check(key, 'STACKOVERFLOW_KEY is empty; anonymous access is not accepted');
  // A pasted space, newline or invisible character would be sent as part of the key.
  check(!/[\s\p{C}]/u.test(key), 'STACKOVERFLOW_KEY contains whitespace or control characters');
  const query = new URLSearchParams({ site: 'stackoverflow', key });
  const { status, body } = await get(fetcher, `https://api.stackexchange.com/2.3/info?${query}`,
    { Accept: 'application/json' });
  if (Number.isSafeInteger(body?.backoff)) log(`Stack Exchange asks for a ${body.backoff}s backoff before another call.`);
  const errorId = Number.isSafeInteger(body?.error_id) ? body.error_id : null;
  const hint = { 400: ': the key was probably rejected', 502: ': throttled, inconclusive' }[errorId] ?? '';
  // Any error field means failure, whatever its type: the wrapper only carries them on errors.
  const failed = ['error_id', 'error_name', 'error_message'].some(name => Object.hasOwn(body ?? {}, name));
  check(status === 200 && !failed, `Stack Exchange refused the request (HTTP ${status}, error_id ${errorId})${hint}`);
  const count = value => Number.isSafeInteger(value) && value >= 0;
  check(Array.isArray(body?.items) && body.items.length > 0 && count(body.quota_max) && count(body.quota_remaining)
    && body.quota_remaining <= body.quota_max && (body.backoff === undefined || count(body.backoff)),
    'invalid Stack Exchange answer');
  log(`Stack Exchange quota_max ${body.quota_max}, quota_remaining ${body.quota_remaining}`);
  check(body.quota_max >= KEYED_QUOTA, `quota_max ${body.quota_max} is below the keyed quota: the key was not applied`);
  log('Stack Exchange accepted the request with this key: PASS');
  log('Not checked: which registered key it is. The quota is shared by IP and identifies none.');
}

async function main(mode, env, fetcher, log) {
  check(env.GITHUB_ACTIONS === 'true' && env.GITHUB_REPOSITORY === REPOSITORY && env.GITHUB_REF === 'refs/heads/main',
    'the probe only runs in Actions on main of this repository');
  if (mode === 'app') {
    return checkApp({ appId: env.TTAP_APP_ID, installationId: env.TTAP_APP_INSTALLATION_ID,
      privateKey: env.TTAP_APP_PRIVATE_KEY, now: Math.floor(Date.now() / 1000), fetcher, log });
  }
  check(mode === 'stackoverflow', 'unknown mode');
  return checkStackOverflow({ key: env.STACKOVERFLOW_KEY, fetcher, log });
}

if (require.main === module) {
  main(process.argv[2], process.env, fetch, console.log).then(
    () => console.log('Result: PASS'),
    error => {
      console.error('Result: FAIL - ' + (error instanceof ProbeError ? error.message : 'unexpected error'));
      process.exitCode = 1;
    });
}
module.exports = { checkApp, checkStackOverflow, ProbeError };
