/* Synthetic App authentication tests; no network or real credentials. */
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { mint, emit } = require('../scripts/weekly_app_token.cjs');

const { privateKey, publicKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs8', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } });
const TOKEN = 'synthetic_token_value_123456789';
const NOW = 1800000000;
const args = { appId: '42', installationId: '123', repositoryId: '10', privateKey, now: NOW };
const response = () => ({ status: 201, json: async () => ({ token: TOKEN,
  expires_at: new Date((NOW + 3600) * 1000).toISOString(), repository_selection: 'selected',
  repositories: [{ id: 10, full_name: 'Sam-24-dev/Technology-trend-analysis-platform' }],
  permissions: { contents: 'write', pull_requests: 'write', metadata: 'read' } }) });

test('signs an exact scoped App request using a valid short-lived JWT', async () => {
  const fetcher = async (url, options) => {
    assert.equal(url, 'https://api.github.com/app/installations/123/access_tokens');
    assert.equal(options.redirect, 'error');
    assert.ok(options.headers.Authorization.startsWith('Bearer '));
    const [header, payload, signature] = options.headers.Authorization.slice(7).split('.');
    const claims = JSON.parse(Buffer.from(payload, 'base64url'));
    assert.deepEqual(claims, { iat: NOW - 60, exp: NOW + 540, iss: '42' });
    assert.equal(crypto.verify('RSA-SHA256', Buffer.from(`${header}.${payload}`), publicKey,
      Buffer.from(signature, 'base64url')), true);
    assert.deepEqual(JSON.parse(options.body), { repositories: ['Technology-trend-analysis-platform'],
      permissions: { contents: 'write', pull_requests: 'write' } });
    return response();
  };
  assert.equal(await mint({ ...args, fetcher }), TOKEN);
});

test('rejects wrong identity, repository, permissions or expired token', async () => {
  await assert.rejects(mint({ ...args, repositoryId: '0', fetcher: async () => response() }));
  for (const defect of ['repo', 'permissions', 'extra_permission', 'expired', 'status']) {
    const fetcher = async () => {
      const result = response();
      const body = await result.json();
      if (defect === 'repo') body.repositories[0].id = 11;
      if (defect === 'permissions') body.permissions.contents = 'read';
      if (defect === 'extra_permission') body.permissions.workflows = 'write';
      if (defect === 'expired') body.expires_at = new Date((NOW - 1) * 1000).toISOString();
      if (defect === 'status') result.status = 403;
      result.json = async () => body;
      return result;
    };
    await assert.rejects(mint({ ...args, fetcher }));
  }
});

test('masks before writing only to an existing runner output', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'weekly-app-test-'));
  const output = path.join(root, 'output');
  fs.writeFileSync(output, '');
  const events = [];
  emit(TOKEN, output, root, line => events.push(line));
  assert.deepEqual(events, [`::add-mask::${TOKEN}`]);
  assert.equal(fs.readFileSync(output, 'utf8'), `token=${TOKEN}\n`);
  assert.throws(() => emit(TOKEN, __filename, root, () => {}));
});
