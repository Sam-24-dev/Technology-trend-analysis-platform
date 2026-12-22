/* Synthetic App authentication tests; no network or real credentials. */
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { inspect } = require('node:util');
const { mint, emit, isToken, maskToken, mintAndEmit, revoke } = require('../scripts/weekly_app_token.cjs');

const { privateKey, publicKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs8', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } });
const TOKEN = 'synthetic_token_value_123456789';
const NOW = 1800000000;
const args = { appId: '42', installationId: '123', repositoryId: '10', privateKey, now: NOW };
const response = () => ({ status: 201, json: async () => ({ token: TOKEN,
  expires_at: new Date((NOW + 3600) * 1000).toISOString(), repository_selection: 'selected',
  repositories: [{ id: 10, full_name: 'Sam-24-dev/Technology-trend-analysis-platform' }],
  permissions: { contents: 'write', pull_requests: 'write', metadata: 'read' } }) });

function transport(create, calls = [], scope = { total_count: 1,
  repositories: [{ id: 10, full_name: 'Sam-24-dev/Technology-trend-analysis-platform' }] }, token = TOKEN) {
  return async (url, options) => {
    calls.push(options.method);
    if (['GET', 'DELETE'].includes(options.method)) {
      assert.equal(url, 'https://api.github.com/installation/' +
        (options.method === 'GET' ? 'repositories?per_page=100' : 'token'));
      assert.equal(options.headers.Authorization, `Bearer ${token}`);
      assert.equal(options.redirect, 'error');
      return options.method === 'DELETE' ? { status: 204 } : { status: 200, json: async () => scope };
    }
    assert.equal(options.method, 'POST');
    assert.equal(url, 'https://api.github.com/app/installations/123/access_tokens');
    return create(url, options);
  };
}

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
  assert.equal(await mint({ ...args, fetcher: transport(fetcher) }), TOKEN);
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
    const calls = [];
    await assert.rejects(mint({ ...args, fetcher: transport(fetcher, calls) }));
    assert.equal(calls.includes('DELETE'), defect !== 'status');
  }
});

const FORMATS = [TOKEN, 'ghs_42_synthetic.header.signature', 'ghs_' + 'x'.repeat(5000), 'opaque%credential'];
for (const token of FORMATS) {
  test('opaque tokens mask and emit without format or fixed-length dependence: ' + token.length, async () => {
    const calls = [];
    const fetcher = transport(async () => {
      const body = await response().json(); body.token = token;
      return { status: 201, json: async () => body };
    }, calls, undefined, token);
    assert.equal(await mint({ ...args, fetcher }), token);
    assert.deepEqual(calls, ['POST', 'GET']); // Successful mint remains usable.
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'weekly-app-opaque-'));
    const output = path.join(root, 'output'); fs.writeFileSync(output, '');
    const masked = []; emit(token, output, root, line => masked.push(line));
    assert.equal(masked[0], '::add-mask::' + token.replace(/%/g, '%25'));
    assert.equal(fs.readFileSync(output, 'utf8'), 'token=' + token + '\n');
  });
}

for (const token of [null, undefined, 123, {}, '', ' ', 'a b', 'a\nb', 'a\rb', 'a\0b', 'a\tb',
  'a\n', 'a\r', 'a\r\n', '\u007f', '\u0085']) {
  test('reject unsafe opaque input: ' + JSON.stringify(token), () => {
    assert.equal(isToken(token), false);
    assert.throws(() => maskToken(token, () => assert.fail('must not log')));
    assert.throws(() => emit(token, 'unused', 'unused'));
  });
}

for (const defect of ['absent_repositories', 'null_repositories', 'extra_scope', 'no_scope', 'bad_expiry', 'scope_error', 'wrong_scope_id', 'wrong_scope_name']) {
  test('response shape and independent scope: ' + defect, async () => {
    const calls = [];
    const scope = { total_count: defect === 'extra_scope' ? 2 : defect === 'no_scope' ? 0 : 1,
      repositories: [{ id: 10, full_name: 'Sam-24-dev/Technology-trend-analysis-platform' }] };
    const create = async () => {
      const body = await response().json();
      if (['absent_repositories', 'wrong_scope_id', 'wrong_scope_name'].includes(defect)) delete body.repositories;
      if (defect === 'wrong_scope_id') scope.repositories[0].id = 11;
      if (defect === 'wrong_scope_name') scope.repositories[0].full_name = 'Sam-24-dev/other';
      if (defect === 'null_repositories') body.repositories = null;
      if (defect === 'bad_expiry') body.expires_at = 'invalid';
      return { status: 201, json: async () => body };
    };
    const normal = transport(create, calls, scope);
    const fetcher = async (url, options) => {
      if (defect === 'scope_error' && options.method === 'GET') throw new Error('synthetic sensitive detail');
      return normal(url, options);
    };
    if (defect === 'absent_repositories') {
      assert.equal(await mint({ ...args, fetcher }), TOKEN);
      assert.deepEqual(calls, ['POST', 'GET']);
    } else {
      await assert.rejects(mint({ ...args, fetcher }), { message: 'Invalid App token response' });
      assert.equal(calls.at(-1), 'DELETE');
    }
  });
}

test('emission failure revokes, successful emission does not revoke before use', async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'weekly-app-emission-'));
  for (const token of FORMATS) {
    const events = [], mask = '::add-mask::' + token.replace(/%/g, '%25'), log = line => events.push(line);
    const fetcher = transport(async () => ({ status: 201,
      json: async () => ({ ...await response().json(), token }) }), events, undefined, token);
    await assert.rejects(mintAndEmit({ ...args, fetcher }, 'missing', 'missing', log),
      { message: 'App token emission failed' });
    assert.deepEqual(events, ['POST', mask, 'GET', 'DELETE']); // Masked before the token's first use.
    events.length = 0;
    const output = path.join(root, 'output'); fs.writeFileSync(output, '');
    await mintAndEmit({ ...args, fetcher }, output, root, log);
    assert.deepEqual(events, ['POST', mask, 'GET', mask]);
    assert.equal(fs.readFileSync(output, 'utf8'), 'token=' + token + '\n');
  }
});

test('failed cleanup reports no credential or transport exception', async () => {
  const fetcher = async (_url, options) => {
    if (options.method === 'POST') return response();
    throw new Error(TOKEN);
  };
  await assert.rejects(mint({ ...args, fetcher }), error => {
    assert.equal(error.message, 'Invalid App token response; token revocation failed');
    assert.ok(!error.message.includes(TOKEN)); return true;
  });
});

test('partial output write failure revokes and errors do not disclose the token', async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'weekly-app-write-failure-'));
  const output = path.join(root, 'output'); fs.writeFileSync(output, '');
  const calls = [], messages = [], write = fs.writeFileSync;
  try {
    fs.writeFileSync = () => { throw new Error(TOKEN); };
    await assert.rejects(mintAndEmit({ ...args, fetcher: transport(async () => response(), calls) },
      output, root, line => messages.push(line)), { message: 'App token emission failed' });
  } finally { fs.writeFileSync = write; }
  assert.deepEqual(calls, ['POST', 'GET', 'DELETE']);
  assert.deepEqual(messages, ['::add-mask::' + TOKEN, '::add-mask::' + TOKEN]);
  assert.equal(fs.readFileSync(output, 'utf8'), '');
});

test('scope failures revoke without putting the credential in the public error', async () => {
  const token = 'synthetic_leak_marker_value';
  const reply = (status, json) => async () => ({ status, json });
  const cases = {
    transport: async () => { throw new Error(token); },
    json: reply(200, async () => { throw new Error(token); }),
    refused: reply(403, async () => ({ message: token })),
    repository: reply(200, async () => ({ total_count: 1, repositories: [{ id: 11, full_name: token }] })),
  };
  for (const [name, scope] of Object.entries(cases)) {
    const events = [];
    const normal = transport(async () => ({ status: 201,
      json: async () => ({ ...await response().json(), token }) }), events, undefined, token);
    const fetcher = async (url, options) => options.method === 'GET' ? scope() : normal(url, options);
    await assert.rejects(mint({ ...args, fetcher }), error => {
      assert.equal(error.message, 'Invalid App token response', name);
      assert.ok(!inspect(error).includes(token), name);
      return true;
    });
    assert.deepEqual(events, ['POST', 'DELETE'], name);
  }
});

test('revocation succeeds only on 204 and never follows redirects', async () => {
  for (const status of [204, 200, 202, 302, 401, 403, 404, 500]) {
    const redirects = [];
    const attempt = revoke(TOKEN, async (_url, options) => { redirects.push(options.redirect); return { status }; });
    if (status === 204) await attempt;
    else await assert.rejects(attempt, { message: 'App token revocation failed' });
    assert.deepEqual(redirects, ['error']);
  }
});

test('a refused DELETE is reported after validation or emission failure', async () => {
  const refusing = scope => {
    const normal = transport(async () => response(), [], scope);
    return async (url, options) => options.method === 'DELETE' ? { status: 403 } : normal(url, options);
  };
  await assert.rejects(mint({ ...args, fetcher: refusing({ total_count: 2 }) }),
    { message: 'Invalid App token response; token revocation failed' });
  await assert.rejects(mintAndEmit({ ...args, fetcher: refusing() }, 'missing', 'missing', () => {}),
    { message: 'App token emission and revocation failed' });
});

// Inspect explicit job/step boundaries and exact consumers, not an earlier aggregate/discover command.
function assertFinalCleanup(source, job, consumer) {
  const lines = source.replace(/\r\n/g, '\n').split('\n'), start = lines.indexOf(`  ${job}:`);
  assert.ok(start >= 0, 'consumer job must exist');
  const next = lines.slice(start + 1).findIndex(line => /^  [A-Za-z_][\w-]*:/.test(line));
  const jobLines = lines.slice(start + 1, next < 0 ? undefined : start + 1 + next);
  const steps = jobLines.join('\n').split(/^      - /m).slice(1);
  const uses = steps.map((step, index) => step.includes('steps.app.outputs.token') ? index : -1).filter(i => i >= 0);
  const consumers = steps.map((step, index) => step.split('\n').includes(`        run: ${consumer}`) ? index : -1).filter(i => i >= 0);
  const cleanups = steps.map((step, index) => step.split('\n').includes('        run: node scripts/weekly_app_token.cjs --revoke') ? index : -1).filter(i => i >= 0);
  assert.equal(consumers.length, 1, 'exact consumer must exist once');
  assert.equal(cleanups.length, 1, 'cleanup must exist once');
  assert.ok(steps[consumers[0]].includes('TTAP_PUBLISH_TOKEN: ${{ steps.app.outputs.token }}'));
  assert.ok(steps[cleanups[0]].includes("if: ${{ always() && steps.app.outputs.token != '' }}"));
  assert.ok(cleanups[0] > consumers[0], 'cleanup must follow consumer');
  assert.equal(uses.at(-1), cleanups[0], 'no legitimate token use after cleanup');
}

for (const [workflow, job, consumer] of [
  ['etl_semanal.yml', 'job_publish', 'python -m scripts.run_weekly_publish'],
  ['weekly_publication_recovery.yml', 'recover', 'python -m scripts.run_weekly_publication_recovery'],
]) {
  test('consumer cleanup order and rejected premature/missing steps: ' + workflow, () => {
    const source = fs.readFileSync(path.join(__dirname, '../.github/workflows', workflow), 'utf8').replace(/\r\n/g, '\n');
    assertFinalCleanup(source, job, consumer);
    const at = source.indexOf('      - name: Revoke publisher token after use');
    const cleanup = source.slice(at), without = source.slice(0, at);
    const before = without.lastIndexOf('      - name:'); // Immediately before the actual final consumer.
    assert.throws(() => assertFinalCleanup(without.slice(0, before) + cleanup + without.slice(before), job, consumer), /cleanup must follow/);
    assert.throws(() => assertFinalCleanup(without, job, consumer), /cleanup must exist/);
    assert.throws(() => assertFinalCleanup(source.replace(`run: ${consumer}\n`, 'run: echo missing\n'), job, consumer), /consumer must exist/);
  });
}

test('transport rejects wrong scope/revocation endpoints and credentials', async () => {
  const fetcher = transport(async () => response());
  for (const method of ['GET', 'DELETE']) {
    const url = 'https://api.github.com/installation/' + (method === 'GET' ? 'repositories?per_page=100' : 'token');
    await assert.rejects(fetcher(url + '/wrong', { method, headers: { Authorization: `Bearer ${TOKEN}` } }));
    await assert.rejects(fetcher(url, { method, headers: { Authorization: 'Bearer synthetic_wrong_token' } }));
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

test('CLI distinguishes cleanup failure without exposing token or exception', () => {
  const { spawnSync } = require('node:child_process');
  for (const cleanup of [false, true]) {
    const result = spawnSync(process.execPath, [path.join(__dirname, '../scripts/weekly_app_token.cjs'),
      ...(cleanup ? ['--revoke'] : [])], { encoding: 'utf8', env: {
      GITHUB_ACTIONS: cleanup ? 'true' : 'false',
      GITHUB_REPOSITORY: 'Sam-24-dev/Technology-trend-analysis-platform', TTAP_PUBLISH_TOKEN: 'synthetic\nunsafe',
    } });
    assert.equal(result.status, 1);
    assert.equal(result.stdout, '');
    assert.equal(result.stderr.trim(), cleanup ? 'GitHub App token cleanup failed' : 'GitHub App authentication failed');
  }
});

test('CLI cleanup exits non-zero unless GitHub answers 204', () => {
  const { spawnSync } = require('node:child_process');
  for (const [status, code, stderr] of [[204, 0, ''], [403, 1, 'GitHub App token cleanup failed']]) {
    const result = spawnSync(process.execPath, ['--import',
      `data:text/javascript,globalThis.fetch=async()=>({status:${status}})`,
      path.join(__dirname, '../scripts/weekly_app_token.cjs'), '--revoke'], { encoding: 'utf8', env: {
      GITHUB_ACTIONS: 'true', GITHUB_REPOSITORY: 'Sam-24-dev/Technology-trend-analysis-platform',
      TTAP_PUBLISH_TOKEN: TOKEN } });
    assert.deepEqual([result.status, result.stdout, result.stderr.trim()], [code, '', stderr]);
  }
});
