/* Execute the actual diagnostic JavaScript with synthetic transport and credentials. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { mint } = require('../scripts/weekly_app_token.cjs');
const yaml = fs.readFileSync(path.join(__dirname, '../.github/workflows/ttap_app_authentication.yml'), 'utf8');
const source = yaml.split("node <<'JS'\n")[1].split('\n          JS')[0]
  .split('\n').map(line => line.replace(/^          /, '')).join('\n');
const privateKey = crypto.generateKeyPairSync('rsa', { modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs8', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } }).privateKey;
const repository = { id: 1123042169, full_name: 'Sam-24-dev/Technology-trend-analysis-platform' };
const permissions = { contents: 'write', metadata: 'read', pull_requests: 'write' };

for (const defect of ['none', 'key', 'app', 'installation', 'extra_permission', 'extra_repository', 'revoke']) {
  test('probe transport and redaction: ' + defect, async () => {
    const messages = [], summaries = [], calls = [];
    const process = { env: { TTAP_APP_ID: '6338806', TTAP_APP_INSTALLATION_ID: '195925429',
      TTAP_APP_PRIVATE_KEY: defect === 'key' ? 'invalid' : privateKey,
      GITHUB_REPOSITORY: repository.full_name, GITHUB_REPOSITORY_ID: String(repository.id),
      GITHUB_STEP_SUMMARY: 'synthetic' }, exitCode: 0 };
    const fetcher = async (url, options) => {
      const endpoint = new URL(url).pathname;
      calls.push([endpoint, options.method]);
      let status = 200, body;
      if (endpoint === '/app') body = { id: defect === 'app' ? 1 : 6338806,
        slug: 'ttap-weekly-publisher', owner: { login: 'Sam-24-dev' }, permissions, events: [] };
      else if (endpoint === '/app/installations/195925429') body = {
        id: defect === 'installation' ? 1 : 195925429, app_id: 6338806,
        account: { login: 'Sam-24-dev' }, repository_selection: 'selected', suspended_at: null,
        permissions: defect === 'extra_permission' ? { ...permissions, workflows: 'write' } : permissions };
      else if (endpoint.endsWith('/access_tokens')) {
        assert.deepEqual(JSON.parse(options.body), { permissions: { contents: 'write', pull_requests: 'write' } });
        status = 201;
        body = { token: 'synthetic_token_1234567890123456', repository_selection: 'selected',
          permissions, repositories: [repository], expires_at: new Date(Date.now() + 3600000).toISOString() };
      } else if (endpoint === '/installation/repositories') body = {
        total_count: defect === 'extra_repository' ? 2 : 1, repositories: [repository] };
      else if (endpoint === '/installation/token') status = defect === 'revoke' ? 403 : 204;
      else throw new Error('Unexpected endpoint');
      return { status, json: async () => body };
    };
    const run = new Function('process', 'fetch', 'AbortSignal', 'console', 'require',
      source.replace('(async () => {', 'return (async () => {'));
    const promise = run(process, fetcher, AbortSignal,
      { error: value => messages.push(value), log: value => messages.push(value) },
      name => name === './scripts/weekly_app_token.cjs' ? { mint } : name === 'node:fs' ?
        { appendFileSync: (_file, value) => summaries.push(value) } : require(name));
    await promise;
    assert.equal(process.exitCode, defect === 'none' ? 0 : 1);
    assert.match(summaries.join(''), defect === 'none' ? /Result: PASS/ : /Result: FAIL/);
    assert.ok(![...messages, ...summaries].join('').includes('synthetic_token_'));
    assert.ok(![...messages, ...summaries].join('').includes(privateKey));
    assert.ok(calls.every(([endpoint, method]) => method === 'GET' ||
      (method === 'POST' && endpoint.endsWith('/access_tokens')) ||
      (method === 'DELETE' && endpoint === '/installation/token')));
    if (['none', 'extra_repository', 'revoke'].includes(defect)) {
      assert.ok(calls.some(([endpoint]) => endpoint === '/installation/token'));
    }
  });
}
