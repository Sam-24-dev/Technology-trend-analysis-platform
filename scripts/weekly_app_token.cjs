/* Mint one repository-scoped GitHub App installation token without new Actions. */
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const REPOSITORY = 'Sam-24-dev/Technology-trend-analysis-platform';
const API = 'https://api.github.com';

function positive(value) {
  if (typeof value !== 'string' || !/^[1-9][0-9]*$/.test(value)) throw new Error('Invalid App identity');
  return value;
}

// Tokens are opaque HTTP credentials, not client-validated JWTs. Exclude whitespace/control bytes.
function isToken(value) {
  return typeof value === 'string' && value.length > 0 && !/[^\x21-\x7e]/.test(value);
}

function maskToken(token, log = console.log) {
  if (!isToken(token)) throw new Error('Invalid App token');
  log('::add-mask::' + token.replace(/%/g, '%25'));
}

async function revoke(token, fetcher) {
  if (!isToken(token)) throw new Error('Invalid App token');
  try {
    const response = await fetcher(`${API}/installation/token`, {
      method: 'DELETE', redirect: 'error', signal: AbortSignal.timeout(30000),
      headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json' },
    });
    if (response.status !== 204) throw new Error();
  } catch (_) { throw new Error('App token revocation failed'); }
}

function exactRepository(repositories, repositoryId) {
  return Array.isArray(repositories) && repositories.length === 1
    && String(repositories[0]?.id) === repositoryId && repositories[0]?.full_name === REPOSITORY;
}

async function mint({ appId, installationId, repositoryId, privateKey, now, fetcher, onToken = () => {} }) {
  positive(appId);
  positive(installationId);
  positive(repositoryId);
  if (!Number.isSafeInteger(now) || now <= 0 || typeof privateKey !== 'string' || typeof fetcher !== 'function') {
    throw new Error('Invalid App token configuration');
  }
  const key = crypto.createPrivateKey(privateKey);
  if (key.asymmetricKeyType !== 'rsa' || key.asymmetricKeyDetails.modulusLength < 2048) {
    throw new Error('Invalid App private key type');
  }
  const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const header = encode({ alg: 'RS256', typ: 'JWT' });
  const claims = encode({ iat: now - 60, exp: now + 540, iss: appId });
  const signed = `${header}.${claims}`;
  const signature = crypto.sign('RSA-SHA256', Buffer.from(signed), key).toString('base64url');
  let response;
  try {
    response = await fetcher(`${API}/app/installations/${installationId}/access_tokens`, {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(30000),
      headers: { Authorization: `Bearer ${signed}.${signature}`, Accept: 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28', 'Content-Type': 'application/json' },
      body: JSON.stringify({ repositories: ['Technology-trend-analysis-platform'],
        permissions: { contents: 'write', pull_requests: 'write' } }),
    });
  } catch (_) {
    throw new Error('GitHub App token request failed');
  }
  if (!response || response.status !== 201) throw new Error('GitHub App token request was rejected');
  let body;
  try { body = await response.json(); } catch (_) { throw new Error('Invalid App token response'); }
  const token = body?.token;
  try {
    if (!isToken(token)) throw new Error();
    onToken(token);
    if (!body
        || !body.permissions || body.permissions.contents !== 'write' || body.permissions.pull_requests !== 'write'
        || Object.entries(body.permissions).some(([name, value]) => !['contents', 'pull_requests', 'metadata'].includes(name)
          || (name === 'metadata' && value !== 'read'))
        || body.repository_selection !== 'selected'
        || (body.repositories !== undefined && !exactRepository(body.repositories, repositoryId))
        || typeof body.expires_at !== 'string' || !Number.isFinite(Date.parse(body.expires_at))
        || Date.parse(body.expires_at) <= now * 1000) throw new Error('Invalid App token response');
    const scope = await fetcher(`${API}/installation/repositories?per_page=100`, {
      method: 'GET', redirect: 'error', signal: AbortSignal.timeout(30000),
      headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json' },
    });
    if (scope.status !== 200) throw new Error();
    const inventory = await scope.json();
    if (inventory?.total_count !== 1 || !exactRepository(inventory.repositories, repositoryId)) throw new Error();
    return token;
  } catch (_) {
    if (isToken(token)) {
      try { await revoke(token, fetcher); }
      catch (_) { throw new Error('Invalid App token response; token revocation failed'); }
    }
    throw new Error('Invalid App token response');
  }
}

function emit(token, output, runnerTemp, log = console.log) {
  if (!isToken(token) || !output || !runnerTemp) throw new Error('Invalid runner output');
  const root = fs.realpathSync(runnerTemp);
  const real = fs.realpathSync(output);
  if (!real.startsWith(root + path.sep) || !fs.statSync(root).isDirectory()) throw new Error('Invalid runner output');
  const initial = fs.lstatSync(output);
  if (!initial.isFile() || initial.isSymbolicLink()) throw new Error('Invalid runner output');
  const fd = fs.openSync(output, fs.constants.O_WRONLY | fs.constants.O_APPEND | (fs.constants.O_NOFOLLOW || 0));
  try {
    const current = fs.fstatSync(fd);
    if (current.ino !== initial.ino || current.dev !== initial.dev || fs.realpathSync(output) !== real) {
      throw new Error('Runner output changed');
    }
    maskToken(token, log);
    fs.writeFileSync(fd, `token=${token}\n`, { encoding: 'utf8' });
  } finally { fs.closeSync(fd); }
}

async function mintAndEmit(config, output, runnerTemp, log = console.log) {
  const token = await mint({ ...config, onToken: value => maskToken(value, log) });
  try { emit(token, output, runnerTemp, log); }
  catch (_) {
    try { await revoke(token, config.fetcher); }
    catch (_) { throw new Error('App token emission and revocation failed'); }
    throw new Error('App token emission failed');
  }
}

async function main() {
  if (process.env.GITHUB_ACTIONS !== 'true' || process.env.GITHUB_REPOSITORY !== REPOSITORY) {
    throw new Error('Unexpected App token context');
  }
  if (process.argv[2] === '--revoke') {
    await revoke(process.env.TTAP_PUBLISH_TOKEN, fetch);
    return;
  }
  await mintAndEmit({ appId: process.env.TTAP_APP_ID, installationId: process.env.TTAP_APP_INSTALLATION_ID,
    repositoryId: process.env.GITHUB_REPOSITORY_ID,
    privateKey: process.env.TTAP_APP_PRIVATE_KEY, now: Math.floor(Date.now() / 1000), fetcher: fetch },
  process.env.GITHUB_OUTPUT, process.env.RUNNER_TEMP);
}

if (require.main === module) main().catch(() => {
  console.error(process.argv[2] === '--revoke' ? 'GitHub App token cleanup failed' : 'GitHub App authentication failed');
  process.exitCode = 1;
});
module.exports = { mint, emit, isToken, maskToken, revoke, mintAndEmit };
