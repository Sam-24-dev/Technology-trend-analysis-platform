/* Synthetic credential probe tests; no network or real credentials. */
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { checkApp, checkStackOverflow, ProbeError } = require('../scripts/credential_probe.cjs');

const pair = () => crypto.generateKeyPairSync('rsa', { modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs1', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } });
const { privateKey, publicKey } = pair();
const SPKI = Buffer.from(publicKey.replace(/-----[^-]+-----|\s/g, ''), 'base64');
const FINGERPRINT = 'SHA256:' + crypto.createHash('sha256').update(SPKI).digest('base64');
const SO_KEY = 'synthetic-stack-value((';
const NOW = 1800000000;
const REPO_PATH = '/repos/Sam-24-dev/Technology-trend-analysis-platform/installation';
const PERMISSIONS = { contents: 'write', metadata: 'read', pull_requests: 'write' };
const app = { id: 42, slug: 'ttap-weekly-publisher', owner: { login: 'Sam-24-dev' },
  permissions: PERMISSIONS, installations_count: 1 };
const installation = { id: 123, app_id: 42, account: { login: 'Sam-24-dev' },
  repository_selection: 'selected', suspended_at: null, permissions: PERMISSIONS };
const reply = (status, body) => ({ status, json: async () => {
  if (body === undefined) throw new SyntaxError('not JSON');
  return body;
} });

function github(replies = {}, calls = []) {
  return async (url, options) => {
    calls.push(url);
    assert.equal(options.method, 'GET');
    assert.equal(options.redirect, 'error');
    assert.equal(options.body, undefined);
    assert.ok(options.signal instanceof AbortSignal);
    const [header, claims, signature] = options.headers.Authorization.replace(/^Bearer /, '').split('.');
    assert.equal(crypto.verify('RSA-SHA256', Buffer.from(`${header}.${claims}`), publicKey,
      Buffer.from(signature, 'base64url')), true);
    assert.deepEqual(JSON.parse(Buffer.from(claims, 'base64url')), { iat: NOW - 60, exp: NOW + 60, iss: '42' });
    const route = url.replace('https://api.github.com', '');
    assert.ok(route === '/app' || route === REPO_PATH, route);
    return replies[route] || reply(200, route === '/app' ? app : installation);
  };
}

async function run(check, config) {
  const lines = [];
  let error = null;
  try { await check({ ...config, log: line => lines.push(line) }); }
  catch (caught) { error = caught; }
  return { lines, error, output: lines.join('\n') + '\n' + (error ? error.message : '') };
}
const appConfig = { appId: '42', installationId: '123', privateKey, now: NOW };
const so = (body, status = 200, calls = []) => ({ key: SO_KEY, fetcher: async (url, options) => {
  calls.push({ url, options });
  return reply(status, body);
} });
const quota = { items: [{ total_questions: 1 }], has_more: false, quota_max: 10000, quota_remaining: 9876 };

function assertNoSecrets(output) {
  for (const secret of [SO_KEY, encodeURIComponent(SO_KEY), 'synthetic-stack-value', 'PRIVATE KEY',
    privateKey.split('\n')[2], 'Bearer', 'eyJ']) assert.ok(!output.includes(secret), 'leaked ' + secret.slice(0, 6));
}

test('accepts the expected App and installation with two read-only requests', async () => {
  const calls = [];
  const result = await run(checkApp, { ...appConfig, fetcher: github({}, calls) });
  assert.equal(result.error, null);
  assert.deepEqual(calls, ['https://api.github.com/app', 'https://api.github.com' + REPO_PATH]);
  assert.ok(result.lines.includes('Private key fingerprint: ' + FINGERPRINT));
  assert.match(result.output, /Not checked: .*token/);
  assertNoSecrets(result.output);
});

test('rejects a wrong identity, permissions or installation', async () => {
  const wrong = (route, base, changes) => changes.map(change => [route, { ...base, ...change }]);
  for (const [route, body] of [...wrong('/app', app, [{ id: 43 }, { slug: 'other-app' }, { owner: { login: 'someone' } },
    { installations_count: 2 }, { permissions: { ...PERMISSIONS, workflows: 'write' } }, { permissions: {} }]),
  ...wrong(REPO_PATH, installation, [{ id: 124 }, { app_id: 43 }, { account: { login: 'someone' } },
    { repository_selection: 'all' }, { suspended_at: '2026-01-01T00:00:00Z' },
    { permissions: { ...PERMISSIONS, administration: 'write' } }])]) {
    const result = await run(checkApp, { ...appConfig, fetcher: github({ [route]: reply(200, body) }) });
    assert.ok(result.error instanceof ProbeError, JSON.stringify(body));
    assertNoSecrets(result.output);
  }
});

test('reports HTTP errors, redirects and invalid bodies as fixed messages', async () => {
  for (const [route, response, expected] of [['/app', reply(401, { message: 'Bearer eyJ echo' }), /HTTP 401/],
    [REPO_PATH, reply(404, {}), /HTTP 404/], ['/app', reply(302, {}), /HTTP 302/], ['/app', reply(200), /HTTP 200/]]) {
    const result = await run(checkApp, { ...appConfig, fetcher: github({ [route]: response }) });
    assert.match(result.error.message, expected);
    assertNoSecrets(result.output);
  }
  const result = await run(checkApp, { ...appConfig,
    fetcher: async (url, options) => { throw new Error(`redirect ${url} ${options.headers.Authorization}`); } });
  assert.match(result.error.message, /request failed/);
  assertNoSecrets(result.output);
});

test('refuses absent or unusable App credentials before any request', async () => {
  const ec = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256',
    privateKeyEncoding: { type: 'pkcs8', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } });
  const unreadable = 'not-pem';
  for (const change of [{ privateKey: undefined }, { privateKey: '' }, { privateKey: unreadable },
    { privateKey: ec.privateKey }, { appId: '' }, { appId: '4.2' }, { installationId: undefined }]) {
    const calls = [];
    const result = await run(checkApp, { ...appConfig, ...change, fetcher: github({}, calls) });
    assert.ok(result.error instanceof ProbeError, Object.keys(change)[0]);
    assert.equal(calls.length, 0);
    assertNoSecrets(result.output);
  }
});

test('rejects an RSA key below the size the publisher accepts, before any request', async () => {
  const short = crypto.generateKeyPairSync('rsa', { modulusLength: 1024,
    privateKeyEncoding: { type: 'pkcs1', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } });
  const calls = [];
  const result = await run(checkApp, { ...appConfig, privateKey: short.privateKey, fetcher: github({}, calls) });
  assert.match(result.error.message, /2048/);
  assert.equal(calls.length, 0);
  assertNoSecrets(result.output);
});

test('shows the fingerprint of a key GitHub does not accept', async () => {
  const other = pair().privateKey;
  const result = await run(checkApp, { ...appConfig, privateKey: other, fetcher: async () => reply(401, {}) });
  assert.ok(result.error instanceof ProbeError);
  assert.match(result.output, /Private key fingerprint: SHA256:/);
  assert.ok(!result.output.includes(FINGERPRINT));
});

test('accepts a keyed Stack Exchange quota with a single GET and reports backoff', async () => {
  const calls = [];
  const result = await run(checkStackOverflow, so({ ...quota, backoff: 17 }, 200, calls));
  assert.match(result.output, /17s backoff/);
  assert.equal(result.error, null);
  assert.equal(calls.length, 1);
  const url = new URL(calls[0].url);
  assert.equal(url.origin + url.pathname, 'https://api.stackexchange.com/2.3/info');
  assert.deepEqual([...url.searchParams], [['site', 'stackoverflow'], ['key', SO_KEY]]);
  assert.equal(calls[0].options.method, 'GET');
  assert.equal(calls[0].options.redirect, 'error');
  assert.match(result.output, /quota_max 10000, quota_remaining 9876/);
  assert.match(result.output, /Not checked: which registered key/);
  assertNoSecrets(result.output);
});

test('never falls back to anonymous Stack Exchange access', async () => {
  for (const key of [undefined, '']) {
    const calls = [];
    const result = await run(checkStackOverflow, { ...so(quota, 200, calls), key });
    assert.match(result.error.message, /empty/);
    assert.equal(calls.length, 0);
  }
  for (const quotaMax of [300, 9999]) {
    const anonymous = await run(checkStackOverflow, so({ ...quota, quota_max: quotaMax, quota_remaining: quotaMax - 1 }));
    assert.match(anonymous.error.message, new RegExp('quota_max ' + quotaMax));
  }
});

test('fails once, without retrying, on Stack Exchange errors and invalid answers', async () => {
  for (const [status, body, expected] of [
    [400, { error_id: 400, error_name: 'bad_parameter', error_message: `key ${SO_KEY}` }, /error_id 400.*key/],
    [400, { error_id: 502, error_name: 'throttle_violation', error_message: SO_KEY }, /error_id 502.*inconclusive/],
    [429, undefined, /HTTP 429/], [503, {}, /HTTP 503/], [200, undefined, /HTTP 200|invalid/], [200, {}, /invalid/],
    [200, { ...quota, items: [] }, /invalid/], [200, { ...quota, quota_max: '10000' }, /invalid/],
    [200, { ...quota, error_id: 400 }, /error_id 400/]]) {
    const calls = [];
    const result = await run(checkStackOverflow, so(body, status, calls));
    assert.match(result.error.message, expected);
    assert.equal(calls.length, 1);
    assertNoSecrets(result.output);
  }
  const redirected = await run(checkStackOverflow,
    { key: SO_KEY, fetcher: async url => { throw new Error('unexpected redirect ' + url); } });
  assert.match(redirected.error.message, /request failed/);
  assertNoSecrets(redirected.output);
});

test('refuses a Stack Exchange key with whitespace or invisible characters before any request', async () => {
  for (const bad of ['   ', ` ${SO_KEY}`, `${SO_KEY}\n`, `${SO_KEY}\r`, `${SO_KEY}\t`, 'synthetic stack', `${SO_KEY}\u0000`,
    `${SO_KEY}\u007f`, `\ufeff${SO_KEY}`, `${SO_KEY}\u200b`, `${SO_KEY}\u00a0`]) {
    const calls = [];
    const result = await run(checkStackOverflow, { ...so(quota, 200, calls), key: bad });
    assert.match(result.error.message, /whitespace or control/, JSON.stringify(bad.length));
    assert.equal(calls.length, 0);
    assertNoSecrets(result.output);
  }
});

test('requires coherent integer quotas', async () => {
  for (const change of [{ quota_remaining: -1 }, { quota_remaining: 10001 }, { quota_remaining: 1.5 },
    { quota_remaining: '9000' }, { quota_max: -1, quota_remaining: -2 }]) {
    const result = await run(checkStackOverflow, so({ ...quota, ...change }));
    assert.match(result.error.message, /invalid/, JSON.stringify(change));
  }
  for (const quotaRemaining of [0, 10000]) {
    const result = await run(checkStackOverflow, so({ ...quota, quota_remaining: quotaRemaining }));
    assert.equal(result.error, null);
  }
});

test('rejects any answer that also carries an error or a malformed backoff', async () => {
  for (const change of [{ error_id: '400', error_name: 'bad_parameter' }, { error_id: null }, { error_id: {} },
    { error_name: 'bad_parameter' }, { error_message: `key ${SO_KEY}` }, { backoff: '17' }, { backoff: -1 }]) {
    const calls = [];
    const result = await run(checkStackOverflow, so({ ...quota, ...change }, 200, calls));
    assert.ok(result.error instanceof ProbeError, JSON.stringify(change));
    assert.doesNotMatch(result.output, /PASS/);
    assert.equal(calls.length, 1);
    assertNoSecrets(result.output);
  }
});

test('CLI is confined to this repository and main, and prints no secrets', () => {
  const script = path.join(__dirname, '../scripts/credential_probe.cjs');
  const context = { GITHUB_ACTIONS: 'true', GITHUB_REF: 'refs/heads/main',
    GITHUB_REPOSITORY: 'Sam-24-dev/Technology-trend-analysis-platform' };
  const throwing = 'data:text/javascript,globalThis.fetch=async(url)=>{throw new Error(url)}';
  const answering = 'data:text/javascript,globalThis.fetch=async()=>({status:200,json:async()=>(' +
    JSON.stringify(quota) + ')})';
  const cli = (mode, env, stub) => spawnSync(process.execPath, ['--import', stub, script, ...mode],
    { encoding: 'utf8', env: { ...env, STACKOVERFLOW_KEY: SO_KEY } });
  const passed = cli(['stackoverflow'], context, answering);
  assert.equal(passed.status, 0, passed.stderr);
  assert.match(passed.stdout, /Result: PASS/);
  assertNoSecrets(passed.stdout + passed.stderr);
  for (const [mode, env] of [[['stackoverflow'], context], [['app'], context], [[], context], [['toString'], context],
    [['stackoverflow'], { ...context, GITHUB_REF: 'refs/heads/other' }],
    [['stackoverflow'], { ...context, GITHUB_REPOSITORY: 'someone/fork' }],
    [['stackoverflow'], { ...context, GITHUB_ACTIONS: 'false' }]]) {
    const result = cli(mode, env, mode[0] === 'stackoverflow' && env === context ? throwing : answering);
    assert.equal(result.status, 1, JSON.stringify([mode, env]));
    assert.match(result.stderr, /Result: FAIL/);
    assertNoSecrets(result.stdout + result.stderr);
  }
  const unexpected = cli(['stackoverflow'], context,
    'data:text/javascript,globalThis.fetch=async(url)=>({get status(){throw new Error(url)},json:async()=>({})})');
  assert.equal(unexpected.stderr.trim(), 'Result: FAIL - unexpected error');
  assertNoSecrets(unexpected.stdout + unexpected.stderr);
});
