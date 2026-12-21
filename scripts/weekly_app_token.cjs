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

async function mint({ appId, installationId, repositoryId, privateKey, now, fetcher }) {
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
  if (!body || typeof body.token !== 'string' || !/^[A-Za-z0-9_]{20,255}$/.test(body.token)
      || !body.permissions || body.permissions.contents !== 'write' || body.permissions.pull_requests !== 'write'
      || Object.entries(body.permissions).some(([name, value]) => !['contents', 'pull_requests', 'metadata'].includes(name)
        || (name === 'metadata' && value !== 'read'))
      || body.repository_selection !== 'selected' || !Array.isArray(body.repositories) || body.repositories.length !== 1
      || String(body.repositories[0].id) !== repositoryId || body.repositories[0].full_name !== REPOSITORY
      || typeof body.expires_at !== 'string' || !Number.isFinite(Date.parse(body.expires_at))
      || Date.parse(body.expires_at) <= now * 1000) throw new Error('Invalid App token response');
  return body.token;
}

function emit(token, output, runnerTemp, log = console.log) {
  if (!/^[A-Za-z0-9_]{20,255}$/.test(token) || !output || !runnerTemp) throw new Error('Invalid runner output');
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
    log(`::add-mask::${token}`);
    fs.writeFileSync(fd, `token=${token}\n`, { encoding: 'utf8' });
  } finally { fs.closeSync(fd); }
}

async function main() {
  if (process.env.GITHUB_ACTIONS !== 'true' || process.env.GITHUB_REPOSITORY !== REPOSITORY) {
    throw new Error('Unexpected App token context');
  }
  const token = await mint({ appId: process.env.TTAP_APP_ID, installationId: process.env.TTAP_APP_INSTALLATION_ID,
    repositoryId: process.env.GITHUB_REPOSITORY_ID,
    privateKey: process.env.TTAP_APP_PRIVATE_KEY, now: Math.floor(Date.now() / 1000), fetcher: fetch });
  emit(token, process.env.GITHUB_OUTPUT, process.env.RUNNER_TEMP);
}

if (require.main === module) main().catch(() => { console.error('GitHub App authentication failed'); process.exitCode = 1; });
module.exports = { mint, emit };
