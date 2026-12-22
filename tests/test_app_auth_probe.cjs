/* Execute the actual diagnostic JavaScript with synthetic transport and credentials. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { mint, isToken, maskToken } = require('../scripts/weekly_app_token.cjs');
const yaml = fs.readFileSync(path.join(__dirname, '../.github/workflows/ttap_app_authentication.yml'), 'utf8')
  .replace(/\r\n/g, '\n');
const source = yaml.split("node <<'JS'\n")[1].split('\n          JS')[0]
  .split('\n').map(line => line.replace(/^          /, '')).join('\n');
const privateKey = crypto.generateKeyPairSync('rsa', { modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs8', format: 'pem' }, publicKeyEncoding: { type: 'spki', format: 'pem' } }).privateKey;
const repository = { id: 1123042169, full_name: 'Sam-24-dev/Technology-trend-analysis-platform' };
const permissions = { contents: 'write', metadata: 'read', pull_requests: 'write' };
const TRUSTED = 'd74c71df964eb86e58d938d3aabe4f2473368b85'; // pragma: allowlist secret (public commit id)
const TOKENS = { modern: 'ghs_6338806_synthetic.header.signature', percent: 'synthetic%token_1234567890' };
const PASSING = ['none', 'modern', 'percent'];
const ISSUED = [...PASSING, 'expired', 'extra_repository', 'revoke'];
const EVIDENCE = ['App identity and permissions: PASS', 'Installation identity and permissions: PASS',
  'Installation token HTTP status: 201', 'Producer token format accepted: true', 'Producer GET HTTP status: 200',
  'Exclusive repository scope: PASS', 'Token revocation: HTTP 204', 'Result: PASS'];

test('trusted SHA and shared-helper guard precede the secret-bearing step', () => {
  const guard = yaml.indexOf("['mint','isToken','maskToken','revoke']");
  const trusted = 'https://api.github.com/repos/Sam-24-dev/Technology-trend-analysis-platform/git/commits/' + TRUSTED;
  assert.ok(yaml.includes(trusted));
  assert.ok(guard > yaml.indexOf(trusted));
  assert.ok(guard < yaml.indexOf('TTAP_APP_PRIVATE_KEY:'));
  assert.ok(!yaml.includes('github.event.pull_request.head.sha'));
});

test('checkout is pinned to the trusted commit and the secret reaches a single step', () => {
  assert.deepEqual([...yaml.matchAll(/^\s+ref: (\S+)/gm)].map(match => match[1]), [TRUSTED]);
  assert.equal(yaml.match(/secrets\./g).length, 1);
  assert.ok(yaml.includes('persist-credentials: false'));
  assert.ok(yaml.includes('permissions:\n  contents: read\n\n'));
});

for (const defect of [...PASSING, 'key', 'app', 'installation', 'extra_permission', 'expired', 'extra_repository', 'revoke']) {
  test('probe transport and redaction: ' + defect, async () => {
    const messages = [], summaries = [], calls = [], timeline = [];
    const token = TOKENS[defect] || 'synthetic_token_1234567890123456';
    const process = { env: { TTAP_APP_ID: '6338806', TTAP_APP_INSTALLATION_ID: '195925429',
      TTAP_APP_PRIVATE_KEY: defect === 'key' ? 'invalid' : privateKey,
      GITHUB_REPOSITORY: repository.full_name, GITHUB_REPOSITORY_ID: String(repository.id),
      GITHUB_STEP_SUMMARY: 'synthetic' }, exitCode: 0 };
    const fetcher = async (url, options) => {
      const endpoint = new URL(url).pathname;
      calls.push([endpoint, options.method]);
      timeline.push(options.method + ' ' + endpoint);
      assert.equal(options.redirect, 'error');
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
        body = { token, repository_selection: 'selected', permissions,
          expires_at: new Date(Date.now() + (defect === 'expired' ? -3600000 : 3600000)).toISOString() };
      } else if (endpoint === '/installation/repositories') body = {
        total_count: defect === 'extra_repository' ? 2 : 1, repositories: [repository] };
      else if (endpoint === '/installation/token') status = defect === 'revoke' ? 403 : 204;
      else throw new Error('Unexpected endpoint');
      return { status, json: async () => body };
    };
    const record = value => { messages.push(value); timeline.push(value); };
    const run = new Function('process', 'fetch', 'AbortSignal', 'console', 'require',
      source.replace('(async () => {', 'return (async () => {'));
    const promise = run(process, fetcher, AbortSignal, { error: record, log: record },
      name => name === './scripts/weekly_app_token.cjs' ? { mint, isToken, maskToken } : name === 'node:fs' ?
        { appendFileSync: (_file, value) => summaries.push(value) } : require(name));
    await promise;
    const passed = PASSING.includes(defect);
    assert.equal(process.exitCode, passed ? 0 : 1);
    assert.match(summaries.join(''), passed ? /Result: PASS/ : /Result: FAIL/);
    assert.ok(messages.includes('Result: ' + (passed ? 'PASS' : 'FAIL')));
    if (passed) assert.deepEqual(EVIDENCE.filter(line => !messages.includes(line)), []);
    else assert.ok(!messages.includes('Result: PASS'));
    // The exact mask command is the only output allowed to carry the credential.
    const mask = '::add-mask::' + token.replace(/%/g, '%25');
    const visible = [...messages.filter(line => line !== mask), ...summaries].join('');
    assert.ok(!visible.includes(token));
    assert.ok(!visible.includes('::add-mask::'));
    assert.ok(![...messages, ...summaries].join('').includes(privateKey));
    assert.ok(calls.every(([endpoint, method]) => method === 'GET' ||
      (method === 'POST' && endpoint.endsWith('/access_tokens')) ||
      (method === 'DELETE' && endpoint === '/installation/token')));
    assert.equal(messages.filter(line => line === mask).length, ISSUED.includes(defect) ? 1 : 0);
    assert.equal(calls.filter(([, method]) => method === 'DELETE').length, ISSUED.includes(defect) ? 1 : 0);
    if (ISSUED.includes(defect)) {
      const at = timeline.indexOf(mask);
      const firstUse = timeline.findIndex(line => /^(GET|DELETE) \/installation\//.test(line));
      assert.ok(at > timeline.indexOf('POST /app/installations/195925429/access_tokens') && at < firstUse,
        'token must be masked after issuance and before its first use');
      assert.equal(messages.includes('Token revocation: HTTP 204'), passed);
    }
  });
}
