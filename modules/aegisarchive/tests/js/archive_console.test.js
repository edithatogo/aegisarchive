const assert = require('node:assert/strict');
const {spawn, spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {once} = require('node:events');
const {existsSync} = require('node:fs');
const {mkdtemp, readFile, rm, writeFile} = require('node:fs/promises');
const http = require('node:http');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {createInterface} = require('node:readline');
const {test} = require('node:test');
const {setTimeout: delay} = require('node:timers/promises');

const root = resolve(__dirname, '../..');
const entry = join(root, 'optional/browser_capture/archive_console.js');
const venv = join(root, '.venv', ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']));
const python = process.env.AEGIS_ARCHIVE_TEST_PYTHON || (existsSync(venv) ? venv : 'python3');
const pythonOK = spawnSync(python, ['-c', 'import sys; sys.exit(sys.version_info[:2] != (3, 15))']).status === 0;

function one(station, request, exitCode = 0) {
  const args = [entry, '--python', python, '--request', JSON.stringify(request)];
  if (station) args.push('--station', station);
  const result = spawnSync(process.execPath, args, {cwd: root, encoding: 'utf8', timeout: 15000});
  assert.equal(result.status, exitCode, result.stderr + '\n' + result.stdout);
  return JSON.parse(result.stdout);
}

async function ask(station, request, exitCode = 0) {
  const client = peer(station);
  const response = await client.request(request);
  client.child.stdin.end();
  assert.equal((await client.exited)[0], exitCode);
  return response;
}

function peer(station) {
  const child = spawn(process.execPath, [entry, '--python', python, '--station', station, '--stdio'], {
    cwd: root, stdio: ['pipe', 'pipe', 'inherit'],
  });
  const input = createInterface({input: child.stdout})[Symbol.asyncIterator]();
  const exited = once(child, 'exit');
  let count = 0;
  return {
    child, exited,
    async request(message) {
      const id = String(++count);
      child.stdin.write(JSON.stringify({...message, id}) + '\n');
      const line = await input.next();
      assert.equal(line.done, false);
      const response = JSON.parse(line.value);
      assert.equal(response.id, id);
      return response;
    },
  };
}

function value(answer) {
  assert.equal(answer.ok, true, JSON.stringify(answer));
  return answer.result;
}

const stationCode = [
  'import sys, time',
  'from http.server import ThreadingHTTPServer',
  'from pathlib import Path',
  'from cli import launch',
  'class Fixture(launch.AegisArchiveHandler):',
  '    def log_message(self, *args): pass',
  '    def do_POST(self):',
  '        if len(sys.argv) > 2 and self.path == "/__station/capture/start":',
  '            directory = Path(sys.argv[1])',
  '            (directory / "start-seen").touch()',
  '            deadline = time.monotonic() + 5',
  '            while not (directory / "release-start").is_file() and time.monotonic() < deadline:',
  '                time.sleep(0.02)',
  '        if len(sys.argv) > 2 and self.path == "/__station/capture/stop":',
  '            (Path(sys.argv[1]) / "stop-seen").touch()',
  '        super().do_POST()',
  'server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)',
  'port = server.server_port',
  'Fixture.allowed_hosts = {f"127.0.0.1:{port}"}',
  'server.capture_bridge = launch.capture_bridge.CaptureBridge(Path(sys.argv[1]) / "capture-logs", port)',
  'print(f"http://127.0.0.1:{port}", flush=True)',
  'server.serve_forever()',
].join('\n');

async function station(t, directory, ...args) {
  const process = spawn(python, ['-u', '-c', stationCode, directory, ...args], {cwd: root, stdio: ['ignore', 'pipe', 'inherit']});
  t.after(() => { if (process.exitCode === null) process.kill(); });
  const lines = createInterface({input: process.stdout});
  const address = await Promise.race([
    once(lines, 'line'),
    once(process, 'close').then(([code, signal]) => { throw new Error(`Fixture station exited before binding (${signal ?? code})`); }),
  ]);
  return address[0];
}

async function site(t, serve) {
  const server = http.createServer(serve);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => { server.closeAllConnections(); server.close(); });
  return 'http://127.0.0.1:' + server.address().port;
}

async function fixtureProfile(target) {
  const profile = JSON.parse(await readFile(join(root, 'profiles/default_polite.json'), 'utf8'));
  profile.target.allowed_domains = ['127.0.0.1'];
  profile.target.seed_urls.tier_1_core = [target];
  profile.target.max_pages = 6;
  Object.assign(profile.politeness, {min_delay_ms: 250, max_delay_ms: 250, max_requests_per_minute: 100});
  return profile;
}

const fixtureGate = {timeout: 20000, skip: !pythonOK && 'Archive station tests require a qualified Python 3.15 interpreter'};

test('Archive CLI advertises offline tasks and refuses an external station', () => {
  assert.ok(value(one(null, {command: 'help'})).commands.includes('record'));
  assert.ok(value(one(null, {command: 'profiles'})).profiles.includes('default_polite'));
  assert.equal(one(null, {command: 'discover'}, 1).error.code, 'station_required');
  const rejected = spawnSync(process.execPath, [entry, '--station', 'https://example.org', '--stdio'], {encoding: 'utf8'});
  assert.equal(rejected.status, 64);
});

test('Archive CLI reconciles saved coverage, exports filtered graphs and previews rules offline', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-report-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const source = 'https://example.test/';
  const target = 'https://outside.test/page?one=1&two=2';
  const fingerprint = {sha256: 'a'.repeat(64), bytes: 10};
  const resource = {url: source, state: 'captured', status: 200, bytes: 10, sha256: fingerprint.sha256};
  const receipt = {
    schema_version: 1, discovered: 2, counts: {captured: 1, excluded: 1, failed: 0, pending: 0, unsupported: 0},
    resources: [resource, {url: target, state: 'excluded', parentUrl: source}],
    complete: false, limitations: [], archives: {warc: fingerprint, cdx: fingerprint},
    scope_hosts: ['example.test'], link_edges: [{source, target}, {source, target}],
  };
  const input = JSON.stringify(receipt, null, 2) + '\n';
  const path = join(directory, 'coverage.json');
  const sha256 = createHash('sha256').update(input).digest('hex');
  await writeFile(path, input);
  const summary = value(one(null, {command: 'coverage-report', receipt: path, sha256})).report;
  assert.equal(summary.capture_receipt_sha256, sha256);
  assert.equal(summary.receipt_identity_format, 'source_json_utf8');
  assert.equal(summary.storage.captured_payload_bytes, 10);
  assert.equal(one(null, {command: 'coverage-report', receipt: path, sha256: '0'.repeat(64)}, 1).ok, false);
  const graph = {command: 'link-graph', receipt: path};
  assert.deepEqual(value(one(null, {...graph, filter: 'external'})).graph.edges, [{source, target}]);
  assert.deepEqual(value(one(null, {...graph, filter: 'internal'})).graph.edges, []);
  const output = join(directory, 'graph.svg');
  assert.equal(value(one(null, {...graph, format: 'svg', output})).output, output);
  assert.match(await readFile(output, 'utf8'), /one=1&amp;two=2/);
  assert.equal(one(null, {...graph, format: 'svg', output}, 1).ok, false);
  const candidates = [{url: source, kind: 'page'}, {url: target, kind: 'page'}];
  const preview = value(one(null, {command: 'preview-rules', rules: {version: 1, rules: []},
    resources: candidates, allowed_hosts: ['example.test']}));
  assert.deepEqual(preview.decisions.map(row => row.decision.state), ['decided', 'out_of_scope']);
  if (process.platform !== 'win32') {
    const pipe = join(directory, 'receipt.pipe');
    assert.equal(spawnSync('mkfifo', [pipe]).status, 0);
    assert.equal(one(null, {command: 'coverage-report', receipt: pipe}, 1).error.code, 'invalid_receipt');
  }
});

test('Archive CLI closes its native session when signalled during connection', {
  ...fixtureGate, skip: fixtureGate.skip || (process.platform === 'win32' && 'POSIX SIGTERM delivery is required'),
}, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-connect-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory, 'hold-start');
  const profile = await fixtureProfile(address + '/fixture');
  const client = peer(address);
  t.after(() => { if (client.child.exitCode === null) client.child.kill('SIGKILL'); });
  client.child.stdin.write(JSON.stringify({command: 'start', profile}) + '\n');
  const marker = join(directory, 'start-seen');
  for (let attempt = 0; attempt < 150 && !existsSync(marker); attempt++) await delay(20);
  assert.ok(existsSync(marker), 'native start request reached the station');
  client.child.kill('SIGTERM');
  await writeFile(join(directory, 'release-start'), '');
  assert.equal((await client.exited)[0], 143);
  assert.ok(existsSync(join(directory, 'stop-seen')), 'client closed its own native session before exiting');
});

test('Archive CLI resumes a verified checkpoint and extracts saved bytes', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-console-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory);
  assert.ok(value(one(address, {command: 'station-status'})).station);
  let startRoot, releaseRoot;
  const sawRoot = new Promise(resolvePromise => { startRoot = resolvePromise; });
  const release = new Promise(resolvePromise => { releaseRoot = resolvePromise; });
  const observed = [];
  const host = await site(t, async (request, response) => {
    observed.push(request.url);
    if (request.url === '/') {
      startRoot();
      await release;
      response.setHeader('Content-Type', 'text/html');
      response.end('<!doctype html><a href="/page">Page</a><link rel="stylesheet" href="/style.css">');
    } else if (request.url === '/robots.txt') {
      response.end('User-agent: *\nAllow: /\n');
    } else {
      response.setHeader('Content-Type', request.url.endsWith('.css') ? 'text/css' : 'text/html');
      response.end(request.url.endsWith('.css') ? 'body { color: #111; }' : '<p>Saved fixture page</p>');
    }
  });
  const profile = await fixtureProfile(host + '/');
  const profilePath = join(directory, 'profile.json');
  assert.equal(value(one(null, {command: 'profile-create', profile, output: profilePath})).output, profilePath);
  assert.deepEqual(JSON.parse(await readFile(profilePath, 'utf8')), profile);
  const client = peer(address);
  t.after(() => { releaseRoot(); if (client.child.exitCode === null) client.child.kill(); });
  value(await client.request({command: 'profile-validate', profile}));
  value(await client.request({command: 'debug-start'}));
  value(await client.request({command: 'start', profile}));
  await sawRoot;
  assert.equal(value(await client.request({command: 'pause'})).state, 'paused');
  assert.equal(value(await client.request({command: 'resume'})).state, 'running');
  assert.equal(value(await client.request({command: 'pause'})).state, 'paused');
  assert.equal(value(await client.request({command: 'status'})).processing, true);
  releaseRoot();
  const paused = value(await client.request({command: 'suspend'}));
  assert.equal(paused.state, 'suspended');
  assert.equal((await client.exited)[0], 0);
  const {archives} = value(one(address, {command: 'discover'}));
  assert.equal(archives[0].archive_id, paused.archive_id);
  assert.ok(archives[0].generation >= 1 && archives[0].queued >= 1);
  const resume = {command: 'capture', profile, archive_id: paused.archive_id, generation: paused.generation};
  assert.equal(one(address, {...resume, generation: paused.generation + 1}, 1).error.code, 'checkpoint_mismatch');
  const resumedClient = peer(address);
  t.after(() => { if (resumedClient.child.exitCode === null) resumedClient.child.kill(); });
  const resumed = value(await resumedClient.request(resume));
  assert.equal(resumed.state, 'complete');
  assert.equal(resumed.receipt.archive_id, paused.archive_id);
  assert.equal(value(await resumedClient.request({command: 'coverage'})).coverage.counts.captured, 3);
  assert.ok(Array.isArray(value(await resumedClient.request({command: 'assets'})).assets));
  const audit = value(await resumedClient.request({command: 'audit'})).csv;
  const auditPath = join(directory, 'audit.csv');
  value(await resumedClient.request({command: 'audit', output: auditPath}));
  assert.ok(audit.includes('/style.css'));
  assert.equal(await readFile(auditPath, 'utf8'), audit);
  assert.equal(value(await resumedClient.request({command: 'report'})).report.outcome, 'complete');
  value(await resumedClient.request({command: 'quit'}));
  resumedClient.child.stdin.end();
  assert.equal((await resumedClient.exited)[0], 0);
  assert.equal(observed.filter(url => url === '/').length, 1);
  assert.ok((await readFile(resumed.diagnostic_path, 'utf8')).includes('"outcome": "complete"'));
  assert.ok(value(one(address, {command: 'debug-status'})).saved_events > 0);
  const archive = resumed.receipt.warc_path;
  assert.equal(value(one(null, {command: 'index', archive, query: '/page'})).records.length, 1);
  const output = join(directory, 'saved-page.html');
  const result = value(one(null, {command: 'record', archive, url: host + '/page', output}));
  assert.equal(result.mime_type, 'text/html');
  assert.equal(await readFile(output, 'utf8'), '<p>Saved fixture page</p>');
  assert.equal(one(null, {command: 'record', archive, url: host + '/missing'}, 1).error.code, 'record_unavailable');
  const compressed = join(directory, 'saved.warc.gz');
  const gzip = spawnSync(python, ['-m', 'cli.export_mirror', 'warc-gzip', archive, compressed], {cwd: root, encoding: 'utf8'});
  assert.equal(gzip.status, 0, gzip.stderr);
  assert.equal(value(one(null, {command: 'index', archive: compressed})).records.length, 3);
  assert.deepEqual(observed.sort(), ['/', '/page', '/robots.txt', '/style.css'].sort());
});

test('Archive CLI preserves CORS preflight and shares only allowed response fields', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-cors-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory);
  const observed = [];
  const host = await site(t, (request, response) => {
    observed.push([request.method, request.url, request.headers.origin]);
    if (request.url === '/denied') {
      response.statusCode = 403;
      response.end();
      return;
    }
    response.setHeader('Access-Control-Allow-Origin', address);
    response.setHeader('Access-Control-Allow-Headers', 'x-preservation-agent');
    if (request.method === 'OPTIONS') {
      response.statusCode = 204;
      response.end();
    } else {
      response.setHeader('Content-Type', request.url === '/robots.txt' ? 'text/plain' : 'text/html');
      response.setHeader('X-Private-Fake', 'fixture-only');
      response.end(request.url === '/robots.txt' ? 'User-agent: *\nAllow: /\n' : '<p>Shared CORS fixture</p>');
    }
  });
  const base = {command: 'capture', route: 'browser'};
  const result = value(await ask(address, {...base, profile: await fixtureProfile(host + '/allowed')}));
  assert.equal(result.state, 'complete');
  const captured = value(one(null, {command: 'record', archive: result.receipt.warc_path, url: host + '/allowed'}));
  assert.equal(captured.headers['x-private-fake'], undefined);
  const refused = value(await ask(address, {...base, profile: await fixtureProfile(host + '/denied')}));
  assert.equal(refused.state, 'failed');
  assert.ok(observed.some(([method, path]) => method === 'OPTIONS' && path === '/denied'));
  assert.ok(!observed.some(([method, path]) => method === 'GET' && path === '/denied'));
  assert.ok(observed.every(([, , origin]) => origin === address));
});
