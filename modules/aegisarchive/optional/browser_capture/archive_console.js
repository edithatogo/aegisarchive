/* Headless client for the Archive console. Licensed under Apache-2.0. */
'use strict';

const {spawnSync} = require('node:child_process');
const {constants} = require('node:fs');
const {open, readFile, readdir, unlink} = require('node:fs/promises');
const http = require('node:http');
const {resolve, join, isAbsolute} = require('node:path');
const {createInterface} = require('node:readline');
const {Readable} = require('node:stream');
const {setTimeout: delay} = require('node:timers/promises');
const {parseArgs, promisify} = require('node:util');
const {gunzip} = require('node:zlib');
const {NativeCapture, captureFailureReport} = require('../../web/lib/native_capture.js');
const WarcReader = require('../../web/lib/warc_reader.js');
const CoreCrawler = require('../../web/lib/core_crawler.js');
const ArchiveReports = require('../../web/lib/capture_report.js');

globalThis.PolitenessEngine = require('../../web/lib/politeness_engine.js');
globalThis.WarcWriter = require('../../web/lib/warc_writer.js');
globalThis.SelfReflectionEngine = require('../../web/lib/self_reflection.js');

const root = resolve(__dirname, '../..');
const profiles = join(root, 'profiles');
const remoteFetch = globalThis.fetch.bind(globalThis);
const decompress = promisify(gunzip);
const commands = [
  'help', 'profiles', 'profile', 'profile-create', 'profile-validate', 'discover',
  'start', 'capture', 'pause', 'resume', 'stop', 'suspend', 'wait', 'status', 'recover',
  'assets', 'coverage', 'audit', 'report', 'coverage-report', 'link-graph', 'preview-rules',
  'station-status', 'debug-start', 'debug-status', 'index', 'record', 'quit',
];
const liveOnly = new Set(['start', 'pause', 'resume', 'stop', 'suspend', 'wait', 'quit']);
const usage = [
  'Usage: node optional/browser_capture/archive_console.js [--station http://127.0.0.1:PORT]',
  '       [--python /absolute/python3.15] (--stdio | --request \'{"command":"help"}\')',
  '',
  'Control an Archive station started with cli/launch.py --no-browser.',
  'Profiles, saved coverage reports, rule previews and WARC records are available without a station.',
  'Commands: ' + commands.join(', ') + '. See docs/CLI.md for arguments and examples.',
].join('\n');

class CommandError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

function text(value, field) {
  if (typeof value !== 'string' || !value.trim()) {
    throw new CommandError('invalid_request', 'Provide ' + field + '.');
  }
  return value;
}

function positive(value, field) {
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new CommandError('invalid_request', field + ' must be a positive integer.');
  }
  return value;
}

function stationURL(address) {
  if (typeof address !== 'string' || !/^http:\/\/127\.0\.0\.1:\d{1,5}\/?$/.test(address)) {
    throw new CommandError('invalid_station', 'Use the numeric loopback origin printed by the station.');
  }
  return new URL(address);
}

function stationTransport(station) {
  const agent = new http.Agent({keepAlive: true});
  return (path, options = {}) => new Promise((resolveResponse, reject) => {
    if (typeof path !== 'string' || (path !== '/__station/status' && !path.startsWith('/__station/capture/'))) {
      reject(new TypeError('Unexpected station path.'));
      return;
    }
    const headers = new Headers(options.headers);
    if (options.body) headers.set('Content-Length', String(Buffer.byteLength(options.body)));
    const request = http.request(new URL(path, station), {
      agent, headers: Object.fromEntries(headers), method: options.method || 'GET',
      signal: options.signal,
    }, response => {
      const status = response.statusCode;
      const body = [204, 205, 304].includes(status) ? null : Readable.toWeb(response);
      resolveResponse(new Response(body, {status, headers: response.headers}));
    });
    request.on('error', error => reject(new TypeError('Station connection failed.', {cause: error})));
    request.end(options.body);
  });
}

async function profileNames() {
  return (await readdir(profiles)).filter(name => name.endsWith('.json') && name !== 'schema.json').sort();
}

async function sourceProfile(request) {
  const sources = [request.profile, request.profile_path, request.preset].filter(value => value !== undefined);
  if (sources.length > 1) throw new CommandError('invalid_request', 'Choose one profile source.');
  if (request.profile !== undefined) return structuredClone(request.profile);
  if (request.profile_path !== undefined) {
    return JSON.parse(await readFile(text(request.profile_path, 'profile_path'), 'utf8'));
  }
  const preset = (request.preset ?? 'default_polite') + '.json';
  if (!(await profileNames()).includes(preset)) throw new CommandError('unknown_profile', 'No preset has that name.');
  return JSON.parse(await readFile(join(profiles, preset), 'utf8'));
}

async function buildProfile(request, python) {
  const profile = await sourceProfile(request);
  if (request.target !== undefined) {
    const address = new URL(text(request.target, 'target'));
    if (!['http:', 'https:'].includes(address.protocol) || address.username || address.password) {
      throw new CommandError('invalid_request', 'Target must be an HTTP(S) address without credentials.');
    }
    profile.target = {
      ...profile.target, allowed_domains: [address.hostname], domain_aliases: {}, sitemap_seeds: [],
      seed_urls: {tier_1_core: [address.href], tier_2_breadth: [], tier_3_discovery: []},
    };
  }
  if (request.name !== undefined) profile.profile_name = text(request.name, 'name');
  if (request.robots_policy !== undefined) profile.politeness.robots_policy = request.robots_policy;
  if (request.max_pages !== undefined) profile.target.max_pages = positive(request.max_pages, 'max_pages');
  const script = [
    'import json, sys',
    'from mcp.profile_schema import validate',
    'assert sys.version_info[:2] == (3, 15), "Use the qualified Python 3.15 interpreter"',
    'with open("profiles/schema.json", encoding="utf-8") as f:',
    '    validate(json.load(sys.stdin), json.load(f))',
  ].join('\n');
  const result = spawnSync(python, ['-c', script], {
    cwd: root, input: JSON.stringify(profile), encoding: 'utf8', timeout: 10000,
  });
  if (result.error) throw new CommandError('python_unavailable', 'Select a repository-local Python 3.15 interpreter.');
  if (result.status !== 0) {
    const cause = result.stderr.trim().split('\n').at(-1);
    throw new CommandError('invalid_profile', cause || 'Profile did not validate.');
  }
  return profile;
}

async function newFile(path, data) {
  const destination = text(path, 'output');
  if (!isAbsolute(destination)) throw new CommandError('invalid_request', 'Use an absolute output path.');
  const file = await open(destination, 'wx', 0o600);
  try {
    await file.writeFile(data);
    await file.close();
  } catch (error) {
    await file.close().catch(() => {});
    await unlink(destination).catch(() => {});
    throw error;
  }
  return destination;
}

async function savedCoverageReport(request) {
  const flags = process.platform === 'win32' ? constants.O_RDONLY : constants.O_RDONLY | constants.O_NONBLOCK;
  const file = await open(text(request.receipt, 'receipt'), flags);
  let source;
  try {
    const stat = await file.stat();
    if (!stat.isFile() || stat.size > ArchiveReports.receiptByteLimit) {
      throw new CommandError('invalid_receipt', 'Use a coverage receipt file of at most 16 MiB.');
    }
    const bytes = Buffer.alloc(stat.size + 1);
    let offset = 0;
    while (offset < bytes.length) {
      const {bytesRead} = await file.read(bytes, offset, bytes.length - offset);
      if (!bytesRead) break;
      offset += bytesRead;
    }
    if (offset !== stat.size) throw new CommandError('invalid_receipt', 'Coverage receipt size changed while reading.');
    source = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes.subarray(0, offset));
  } finally {
    await file.close();
  }
  return ArchiveReports.buildReport(ArchiveReports.strictParse(source), request.sha256 ?? null, source);
}

const corsSafe = new Set(['cache-control', 'content-language', 'content-length', 'content-type', 'expires', 'last-modified', 'pragma']);
const headerNames = value => (value || '').split(',').map(name => name.trim().toLowerCase());

// The console sends an anonymous GET with one non-safelisted header. Check
// both preflight and response sharing. The crawler gates the first request.
async function corsFetch(origin, crawler, url, options) {
  const target = new URL(url);
  const headers = new Headers(options.headers);
  const fetchOptions = {method: 'GET', redirect: 'manual', signal: AbortSignal.timeout(30000), credentials: 'omit'};
  const allowsOrigin = response => [origin, '*'].includes(response.headers.get('access-control-allow-origin'));
  const finish = async response => { await response.body?.cancel(); };
  const crossOrigin = target.origin !== origin;
  if (crossOrigin) {
    const requested = [...headers.keys()].filter(name => name !== 'accept').sort();
    if (requested.length) {
      const preflight = await remoteFetch(target, {
        ...fetchOptions, method: 'OPTIONS',
        headers: {Origin: origin, 'Access-Control-Request-Method': 'GET', 'Access-Control-Request-Headers': requested.join(',')},
      });
      const allowed = headerNames(preflight.headers.get('access-control-allow-headers'));
      const permitted = preflight.ok && allowsOrigin(preflight) &&
        (allowed.includes('*') || requested.every(name => allowed.includes(name)));
      if (!preflight.ok) crawler.politeness.recordFailure(url, preflight.status, preflight.headers.get('retry-after'));
      await finish(preflight);
      if (!permitted || (await crawler.politeness.acquirePermission(url)).aborted || crawler.shouldStop) {
        return Response.error();
      }
    }
    headers.set('Origin', origin);
  }
  const response = await remoteFetch(target, {...fetchOptions, headers});
  if ((crossOrigin && !allowsOrigin(response)) || [301, 302, 303, 307, 308].includes(response.status)) {
    if (!response.ok) crawler.politeness.recordFailure(url, response.status, response.headers.get('retry-after'));
    await finish(response);
    return Response.error();
  }
  const exposed = headerNames(response.headers.get('access-control-expose-headers'));
  const shared = [...response.headers].filter(([name]) =>
    name !== 'set-cookie' && name !== 'set-cookie2' &&
    (!crossOrigin || corsSafe.has(name) || exposed.includes('*') || exposed.includes(name)));
  if (!response.ok && !shared.some(([name]) => name === 'retry-after') && response.headers.has('retry-after')) {
    crawler.politeness.recordFailure(url, response.status, response.headers.get('retry-after'));
  }
  return new Response(response.body, {status: response.status, headers: shared});
}

async function readArchive(path) {
  const source = text(path, 'archive');
  let bytes = await readFile(source);
  if (source.toLowerCase().endsWith('.gz')) bytes = await decompress(bytes);
  const reader = new WarcReader();
  const index = await reader.loadWarcBuffer(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
  if (index.warnings.length) throw new CommandError('invalid_archive', index.warnings.join('; '));
  return {reader, index};
}

function recordInfo(record) {
  return {url: record.url, status: record.status, mime_type: record.mimeType,
    bytes: record.bodyBytes.byteLength, is_revisit: record.isRevisit, unresolved: !!record.unresolved};
}

function csvCell(value) {
  const data = typeof value === 'string' && /^\s*[=+\-@]/.test(value) ? "'" + value : value;
  return '"' + String(data ?? '').replaceAll('"', '""') + '"';
}

function liveCoverage(crawler) {
  const resources = [...(crawler?.resourceOutcomes.values() ?? [])];
  const counts = {captured: 0, failed: 0, excluded: 0, pending: 0, unsupported: 0};
  for (const item of resources) if (Object.hasOwn(counts, item.state)) counts[item.state]++;
  return {complete: false, discovered: resources.length, counts, resources};
}
function auditCSV(events) {
  const fields = ['timestamp', 'status', 'latency_ms', 'size_bytes', 'mimeType', 'digest', 'isRevisit', 'url'];
  const output = ['Timestamp,Status,LatencyMs,SizeBytes,MimeType,Digest,IsRevisit,URI'];
  for (const event of events) output.push(fields.map(field => csvCell(event[field])).join(','));
  return output.join('\r\n') + '\r\n';
}

class ArchiveConsole {
  constructor(options) {
    this.station = options.station && stationURL(options.station);
    this.python = options.python || join(root, '.venv', ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']));
    this.state = 'idle';
    this.suspended = false;
    if (this.station) {
      globalThis.location = this.station;
      globalThis.fetch = stationTransport(this.station);
    }
  }

  requireStation() {
    if (!this.station) throw new CommandError('station_required', 'Pass --station with the local station origin.');
  }

  active() {
    return ['connecting', 'running', 'paused', 'stopping', 'finalizing'].includes(this.state);
  }

  status() {
    return {
      state: this.state, archive_id: this.archive?.id, generation: this.archive?.generation,
      processing: !!this.crawler?.processingTask, progress: this.crawler?.getProgressStats(),
      receipt: this.results?.storageReceipt, diagnostic_path: this.diagnosticPath,
      failure: this.report?.outcome === 'failed' ? this.report.events?.[0] : undefined,
    };
  }

  start(request) {
    this.requireStation();
    if (this.starting || this.active()) throw new CommandError('invalid_state', 'A capture is already active.');
    this.starting = this.connect(request).finally(() => { this.starting = undefined; });
    return this.starting;
  }

  async connect(request) {
    await this.running;
    const route = request.route ?? 'native';
    if (!['native', 'browser'].includes(route)) throw new CommandError('invalid_request', 'Choose native or browser route.');
    const profile = await buildProfile(request, this.python);
    if (route === 'browser' && profile.authentication?.mode && profile.authentication.mode !== 'none') {
      throw new CommandError('invalid_profile', 'Use the native route for explicit authentication profiles.');
    }
    const profileHash = await NativeCapture.profileHash(profile, route);
    const crawlerProfile = {
      ...profile, politeness: {...profile.politeness, respect_retry_after: true, adaptive_ewma_backoff: true},
    };
    let checkpoint;
    let existing;
    if (request.archive_id !== undefined) {
      const id = text(request.archive_id, 'archive_id');
      const generation = positive(request.generation, 'generation');
      existing = (await NativeCapture.discoverArchives()).find(item =>
        item.archive_id === id && item.generation === generation && item.profile_hash === profileHash);
      if (!existing) throw new CommandError('checkpoint_mismatch', 'The saved archive ID, generation and profile must all match.');
    }
    Object.assign(this, {state: 'connecting', results: undefined, report: undefined, diagnosticPath: undefined,
      archive: undefined, crawler: undefined, native: undefined, checkpoint: undefined, closing: undefined});
    try {
      this.archive = await NativeCapture.archive();
      if (existing) checkpoint = await this.archive.reopen(existing, profileHash);
      await this.archive.init();
      if (route === 'native') this.native = await NativeCapture.start(profile, this.archive);
      this.crawler = new CoreCrawler(crawlerProfile, {
        streamer: this.archive,
        fetchResource: this.native ? (url, options) => this.native.fetch(url, options)
          : (url, options) => corsFetch(this.station.origin, this.crawler, url, options),
        onRecoveryCheckpoint: state => {
          this.checkpoint = this.archive.checkpoint(state, profileHash);
          return this.checkpoint;
        },
        onStatusChange: state => { this.state = state === 'STOPPED' ? 'finalizing' : state.toLowerCase(); },
        onComplete: async results => {
          this.results = results;
          this.report = SelfReflectionEngine.generateJSONReport(results, {route, native_log_file: this.native?.logFile});
          await this.saveReport();
          this.state = this.report.outcome;
        },
      });
      if (checkpoint) this.crawler.importRecoveryState(checkpoint);
      this.running = this.crawler.start().catch(async error => {
        this.report = captureFailureReport(error, this.crawler);
        this.state = 'failed';
        await this.saveReport();
      }).finally(() => this.closeTransport());
      return this.status();
    } catch (error) {
      this.report = captureFailureReport(error, this.crawler);
      this.state = 'failed';
      await this.closeTransport();
      throw error;
    }
  }

  async saveReport() {
    try { this.diagnosticPath = (await NativeCapture.saveReport(this.report)).log_file; }
    catch { this.diagnosticPath = undefined; }
  }

  closeTransport() {
    if (this.native) {
      // Finalization and receipt are independent of close diagnostics.
      this.closing ??= this.native.close().catch(() => {});
    }
    return this.closing;
  }

  async wait() {
    await this.running;
    return this.status();
  }

  async stop() {
    await this.starting?.catch(() => {});
    if (this.crawler?.isRunning) {
      this.crawler.stop();
      await this.closeTransport();
    }
    return this.wait();
  }

  async suspend() {
    if (!this.crawler?.isRunning) throw new CommandError('invalid_state', 'There is no active capture.');
    this.crawler.pause();
    while (this.crawler.isRunning && (this.crawler.processingTask || !this.crawler.streamerAttached)) await delay(25);
    await this.checkpoint;
    if (!this.crawler.isRunning || !this.archive.generation) {
      throw new CommandError('checkpoint_unavailable', 'Wait for a durable checkpoint before suspending.');
    }
    await this.closeTransport();
    this.suspended = true;
    this.state = 'suspended';
    return this.status();
  }

  async execute(request) {
    switch (request.command) {
      case 'help': return {commands};
      case 'profiles': return {profiles: (await profileNames()).map(name => name.slice(0, -5))};
      case 'profile': return {profile: await sourceProfile(request)};
      case 'profile-validate': await buildProfile(request, this.python); return {valid: true};
      case 'profile-create': {
        const profile = await buildProfile(request, this.python);
        return request.output ? {output: await newFile(request.output, JSON.stringify(profile, null, 2) + '\n')} : {profile};
      }
      case 'discover': this.requireStation(); return {archives: await NativeCapture.discoverArchives()};
      case 'start': return this.start(request);
      case 'capture': await this.start(request); return this.wait();
      case 'status': return this.status();
      case 'wait': return this.wait();
      case 'pause':
        if (!this.crawler?.isRunning) throw new CommandError('invalid_state', 'There is no active capture.');
        this.crawler.pause();
        return this.status();
      case 'resume':
        if (!this.crawler?.isPaused) throw new CommandError('invalid_state', 'The capture is not paused.');
        this.crawler.resume();
        return this.status();
      case 'stop': case 'quit': return this.stop();
      case 'suspend': return this.suspend();
      case 'recover':
        this.requireStation();
        if (this.active()) throw new CommandError('invalid_state', 'Use stop or suspend for your active capture.');
        return NativeCapture.recover();
      case 'assets': return {assets: this.results?.documents ?? this.crawler?.documents ?? []};
      case 'coverage': return {coverage: this.results?.coverage ?? this.report?.coverage ?? liveCoverage(this.crawler)};
      case 'report': return {report: this.report, output: this.diagnosticPath};
      case 'coverage-report': case 'link-graph': {
        const report = await savedCoverageReport(request);
        let result = {report};
        let format = 'json';
        if (request.command === 'link-graph') {
          format = request.format ?? 'json';
          if (!['json', 'svg'].includes(format)) throw new CommandError('invalid_request', 'Choose json or svg.');
          const graph = ArchiveReports.graphData(report, request.filter ?? 'all');
          result = format === 'svg' ? {svg: ArchiveReports.graphSvg(graph)} : {graph};
        }
        if (!request.output) return result;
        const data = format === 'svg' ? result.svg : JSON.stringify(result.report ?? result.graph, null, 2);
        return {output: await newFile(request.output, data), capture_receipt_sha256: report.capture_receipt_sha256};
      }
      case 'preview-rules':
        return {decisions: ArchiveReports.preview(request.rules, request.resources, request.allowed_hosts)};
      case 'station-status': {
        this.requireStation();
        const response = await fetch('/__station/status');
        if (!response.ok) throw new CommandError('station_unavailable', 'The station status endpoint is unavailable.');
        return {station: await response.json()};
      }
      case 'audit': {
        const csv = auditCSV(this.results?.auditLedger ?? this.crawler?.auditLedger ?? []);
        return request.output ? {output: await newFile(request.output, csv)} : {csv};
      }
      case 'debug-start': case 'debug-status': {
        this.requireStation();
        return (await NativeCapture.archive()).session.call(request.command, {});
      }
      case 'index': {
        const {index, reader} = await readArchive(request.archive);
        const query = (request.query ?? '').toLowerCase();
        return {records: [...new Set(index.urls)].filter(url => url.toLowerCase().includes(query))
          .map(url => recordInfo(reader.getRecord(url)))};
      }
      case 'record': {
        const {reader} = await readArchive(request.archive);
        const entry = reader.getRecord(text(request.url, 'url'));
        if (!entry || entry.unresolved) throw new CommandError('record_unavailable', 'There is no complete saved record for this URL.');
        const result = {...recordInfo(entry), headers: entry.headers};
        if (request.output) result.output = await newFile(request.output, entry.bodyBytes);
        return result;
      }
      default: throw new CommandError('unknown_command', 'Use help to list commands.');
    }
  }
}

async function reply(consoleClient, line, persistent) {
  let request;
  try {
    request = JSON.parse(line);
    if (!request || typeof request.command !== 'string' || (request.id !== undefined && typeof request.id !== 'string')) {
      throw new CommandError('invalid_request', 'Supply a command object with documented field types.');
    }
    if (!persistent && liveOnly.has(request.command)) throw new CommandError('stdio_required', 'Use --stdio for that command.');
    const result = await consoleClient.execute(request);
    return {id: request.id, ok: true, result};
  } catch (error) {
    return {id: request?.id, ok: false, error: {
      code: error instanceof SyntaxError ? 'invalid_request' : error.code ?? 'operation_failed',
      message: error.message,
    }};
  }
}

function send(value) {
  return new Promise((resolveWrite, reject) => process.stdout.write(JSON.stringify(value) + '\n',
    error => error ? reject(error) : resolveWrite()));
}

async function main(argv) {
  const {values} = parseArgs({args: argv, options: {
    help: {type: 'boolean', short: 'h'}, station: {type: 'string'}, python: {type: 'string'},
    stdio: {type: 'boolean'}, request: {type: 'string'},
  }});
  if (values.help || argv.length === 0) {
    process.stdout.write(usage + '\n');
    return;
  }
  if (!!values.stdio === (values.request !== undefined)) throw new Error('Choose --stdio or --request.');
  const client = new ArchiveConsole(values);
  for (const [signal, code] of [['SIGINT', 130], ['SIGTERM', 143]]) {
    process.once(signal, async () => { await client.stop(); process.exit(code); });
  }
  if (values.request !== undefined) {
    const result = await reply(client, values.request, false);
    await send(result);
    process.exitCode = !result.ok || result.result.state === 'failed' ? 1 : 0;
    return;
  }
  const lines = createInterface({input: process.stdin, crlfDelay: Infinity, terminal: false});
  for await (const line of lines) {
    const result = await reply(client, line, true);
    await send(result);
    if (client.suspended) process.exit(0);
    if (result.ok && JSON.parse(line).command === 'quit') break;
  }
  lines.close();
  if (client.active()) await client.stop();
}

main(process.argv.slice(2)).catch(error => {
  process.stderr.write('Archive console: ' + error.message + '\n');
  process.exitCode = 64;
});
