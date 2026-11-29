# Implementation plan

## Status: COMPLETED (29 November 2026)

Owner: /root. Initial implementation: /root/repo_boundary_review. Branch: codex/aegis-module-composition-20261128. Parent coordinates publication.

- [x] T1 Route assembled capture data outside immutable application files. (AC1, AC2, AC4)
  - **Files**: cli/launch.py; portable/packaging.py; tests/test_portable_packaging.py; tests/test_module_storage.py (new); this track's metadata and evidence; conductor/backlog.md; conductor/tracks.md.
  - **Change**: Add optional --data-root to the launcher, defaulting to its existing archive directory. Pass the absolute selected root to capture storage and the status payload. Reuse an existing station only if its reported data root matches. Generated portable launchers pass the package's data/aegisarchive directory. Include existing NOTICE and CHECKSUMS.sha256 in assembled application files. Update the existing launcher argument expectation without weakening it. Add the exact regression below.
  - **Verify**:
    ```bash
    python3 -B -m unittest tests.test_module_storage tests.test_portable_packaging -v
    python3 -B scripts/gate.py test
    python3 -B scripts/gate.py leak
    python3 -B cli/launch.py --help
    ```
  - **Done when**: The actual relocated station writes only to the supplied writable root; verification accepts legitimate data writes and keeps immutable checks unchanged. Full baseline outcomes include any environment limitation.
  - **Do not**: Change HTTP security controls or bypass immutable verification; fetch external sources; touch other track ledgers or workflows.

Exact new regression contents:

```python
"""Composition regression: real capture storage must remain outside package code."""
import http.client
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from cli.launch import probe_existing_station
from portable.packaging import assemble, verify

ROOT = Path(__file__).resolve().parents[1]


class ModuleStorageTests(unittest.TestCase):
    def test_relocated_station_keeps_capture_data_outside_immutable_app(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            original = base / 'original'
            assemble(ROOT, original)
            bundle = base / 'relocated bundle with spaces'
            original.rename(bundle)
            data_root = bundle / 'data' / 'aegisarchive'
            before = verify(bundle)
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]

            def request(path, payload=None, headers=None):
                connection = http.client.HTTPConnection('127.0.0.1', port, timeout=2)
                try:
                    connection.request('GET' if payload is None else 'POST', path,
                                       body=None if payload is None else json.dumps(payload),
                                       headers=headers or {})
                    response = connection.getresponse()
                    self.assertEqual(response.status, 200)
                    return json.loads(response.read())
                finally:
                    connection.close()

            with subprocess.Popen(
                    [sys.executable, '-I', '-B', str(bundle / 'app/cli/launch.py'),
                     '--no-browser', '--port', str(port), '--data-root', str(data_root)],
                    cwd=base, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as process:
                try:
                    deadline = time.monotonic() + 10
                    while True:
                        try:
                            status = request('/__station/status')
                            break
                        except OSError:
                            if process.poll() is not None or time.monotonic() >= deadline:
                                self.fail('Packaged station did not start')
                            time.sleep(.05)
                    self.assertEqual(status['data_root'], str(data_root))
                    self.assertTrue(probe_existing_station(port, data_root=str(data_root)))
                    self.assertFalse(probe_existing_station(port, data_root=str(base / 'other')))
                    token = request('/__station/capture/session', headers={'X-Aegis-UI': '1'})['token']
                    headers = {'X-Capture-Token': token, 'Content-Type': 'application/json'}
                    archive = request('/__station/capture/archive-start', {}, headers)
                    configured = request('/__station/capture/start',
                                         {'profile': {'target': {'allowed_domains': ['example.invalid']}}},
                                         headers)
                    debug = request('/__station/capture/debug-start', {}, headers)
                    self.assertEqual(Path(archive['directory']).parent, data_root / 'captures')
                    for result in (configured, debug):
                        path = Path(result['log_file'])
                        self.assertEqual(path.parent, data_root / 'capture-logs')
                        self.assertTrue(path.is_file())
                    self.assertFalse((bundle / 'app/archive').exists())
                finally:
                    process.terminate()
                    process.communicate(timeout=10)
            self.assertEqual(verify(bundle), before)


if __name__ == '__main__':
    unittest.main()
```

- [x] T2 Make isolated MCP startup and lifecycle discovery coherent. (AC3, AC4)
  - **Files**: mcp/server.py; tests/test_module_mcp.py (new); docs/MODULE_INTEGRATION.md (new); this track's metadata and evidence; conductor/backlog.md (task handoff only).
  - **Change**: Resolve trusted checkout imports explicitly under -I, preserve installed prefixed package imports, remove duplicate hidden job branches, add --data-root for job state and default CDX lookup, and advertise the three implemented job tools. Document exact launch commands, limits and the separate optional native runtime qualification. Keep protocolVersion 2024-11-05.
  - **Verify**:
    ```bash
    python3 -B -m unittest tests.test_module_mcp tests.test_headless_jobs tests.test_mcp_profile_review tests.test_smoke -v
    python3 -B scripts/gate.py test
    python3 -B scripts/gate.py leak
    python3 -I -B mcp/server.py --help
    ```
  - **Done when**: A fresh isolated stdio subprocess from a foreign working directory advertises and executes profile, CDX and job operations without writing into the package's app directory; package verification remains unchanged.
  - **Do not**: Add a protocol upgrade, new archive execution tools, global environment changes or native asset repins.

Exact T2 new regression contents:

```python
"""Real isolated MCP startup, discoverability and explicit writable-state contract."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from portable.packaging import assemble, verify

ROOT = Path(__file__).resolve().parents[1]


class ModuleMCPTests(unittest.TestCase):
    def test_isolated_process_uses_selected_data_root_and_advertises_job_tools(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            bundle = base / 'package with spaces'
            assemble(ROOT, bundle)
            before = verify(bundle)
            data = bundle / 'data' / 'aegisarchive'
            data.mkdir()
            (data / 'fixture.cdx').write_text(
                ' CDX N b a m s k r M S V g\n'
                'test,example)/ 20261127000000 https://example.test/ text/html 200 X - - 0 0 fixture.warc\n',
                encoding='utf-8')
            foreign = base / 'unrelated working directory'
            foreign.mkdir()
            (foreign / 'cli.py').write_text('raise RuntimeError("untrusted cwd import")\n')
            (foreign / 'mcp.py').write_text('raise RuntimeError("untrusted cwd import")\n')

            def call(identifier, name, arguments=None):
                return {'jsonrpc': '2.0', 'id': identifier, 'method': 'tools/call',
                        'params': {'name': name, 'arguments': arguments or {}}}

            requests = [
                {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
                {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                call(3, 'list_profiles'),
                call(4, 'job_start', {'spec': {'profile_id': 'default_polite'}, 'run_id': 'fixture'}),
                call(5, 'job_status', {'run_id': 'fixture'}),
                call(6, 'job_transition', {'run_id': 'fixture', 'state': 'cancelled'}),
                call(7, 'search_archive', {'query': 'example.test'}),
                call(8, 'unknown-tool'),
            ]
            process = subprocess.run(
                [sys.executable, '-I', '-B', str(bundle / 'app/mcp/server.py'),
                 '--data-root', str(data)],
                cwd=foreign, input=''.join(json.dumps(item) + '\n' for item in requests),
                capture_output=True, text=True, timeout=15, check=True)
            replies = {item['id']: item for item in map(json.loads, process.stdout.splitlines())}
            self.assertEqual(replies[1]['result']['protocolVersion'], '2024-11-05')
            tools = {tool['name'] for tool in replies[2]['result']['tools']}
            self.assertTrue({'job_start', 'job_status', 'job_transition'} <= tools)

            def result(identifier):
                value = replies[identifier]['result']
                self.assertFalse(value.get('isError', False))
                return json.loads(value['content'][0]['text'])

            self.assertIn('default_polite', {item['id'] for item in result(3)['profiles']})
            self.assertEqual(result(4)['state'], 'queued')
            self.assertEqual(result(5)['run_id'], 'fixture')
            self.assertEqual(result(6)['state'], 'cancelled')
            self.assertEqual(result(7)['total_matches'], 1)
            self.assertTrue(replies[8]['result']['isError'])
            self.assertTrue((data / 'jobs.sqlite').is_file())
            self.assertFalse((bundle / 'app/archive').exists())
            self.assertEqual(verify(bundle), before)


if __name__ == '__main__':
    unittest.main()
```

Exact T2 integration contract contents:

~~~~markdown
# Archive module integration

A source checkout can be pinned as a submodule without installing the Python package. Supply an explicit writable data directory when composing multiple applications.

## Launch contract

From any working directory, use an absolute interpreter, script and data path:

```sh
/approved/python -I -B /suite/modules/aegisarchive/cli/launch.py --data-root /suite/data/aegisarchive
/approved/python -I -B /suite/modules/aegisarchive/mcp/server.py --data-root /suite/data/aegisarchive
```

Windows uses the corresponding approved python.exe and quoted Windows paths. The interpreter and the script remain separate process arguments. No launcher installs packages or downloads a runtime.

| Entry point | Writable-state option | State |
| --- | --- | --- |
| Station launcher | --data-root | capture-logs/ and captures/ below the selected directory |
| MCP stdio server | --data-root | jobs.sqlite and default top-level CDX lookup below the selected directory |
| Headless capture CLI | Existing --output-dir and --log-file | Caller-selected archive output and optional diagnostic log |

Omitting --data-root preserves the standalone source checkout's archive/ directory. The root launchers generated by portable/packaging.py explicitly select data/aegisarchive outside the immutable app/ directory. Source launchers inside app/ retain source-checkout defaults; use the package root launcher for assembled packages.

Station status reports the selected absolute data root. Startup reuses a live station only when it reports the same root; an existing station with a different root remains running and the new station selects another available port.

Explicit file arguments remain file arguments: --data-root is a storage setting, not an operating-system sandbox. In particular, MCP search_archive still accepts an explicit CDX path. Default discovery examines top-level .cdx files in the selected data root; pass the path for a nested capture index.

## MCP capability boundary

The isolated stdio process resolves trusted checkout modules independently of the caller's working directory. Installed prefixed Python package imports are retained; bundled profiles and web assets still require a source checkout or assembled package.

Advertised tools are list_profiles, validate_profile, search_archive, job_start, job_status and job_transition. Job operations record lifecycle state; they do not execute captures or start background workers. Tool failures are marked isError. The current protocol remains 2024-11-05; the separate protocol-upgrade ADR is not implemented by this repair.

## Runtime and qualification boundaries

The main application package declares Python 3.15.2 and the Windows USB runtime uses that version. The separate full-native intelligence bundle still pins Python 3.12.14. These are different qualified runtime profiles. Its pending 3.15 qualification remains in workflow_reconciliation_20261127/T6; this module-composition change does not repin its Python, speech or embedding assets.

The composition regression starts the actual packaged station after relocation, configures a synthetic capture without external requests, writes archive and debug state to the selected root, and verifies that immutable package files remain unchanged. The MCP regression starts a fresh isolated process from an unrelated working directory and checks resource discovery, advertised lifecycle calls, default CDX lookup and package integrity.

These checks establish the storage and process contracts on the recorded test runtime. Hosted checks and acceptance on a target account remain separate evidence. No recorder, coding-agent execution policy or enterprise application-control acceptance is implied.
~~~~

- [x] T3 Repair packaged launch verification from the accepted Ponytail review. (AC4, AC5)
  - **Files**: cli/launch.py; cli/verify_bundle.py; tests/test_module_storage.py; docs/MODULE_INTEGRATION.md; conductor/backlog.md; this track's spec, plan, metadata and evidence.
  - **Change**: The owner explicitly accepted the 28 November review by saying "Incorporate your recommendations." At the existing `if args.verify:` branch, route an assembled app's verification to `portable.packaging.verify()` with the enclosing package root. Recognize the package layout even when its manifest is missing; preserve source-checkout checksum verification. In cli/verify_bundle.py replace the empty-manifest warning and success with a failure. Prevent bytecode writes before local imports, including direct startup without -B. Extend the existing actual-process storage regression to launch unchanged packages with --verify and add bounded tampered/missing-file/missing-manifest refusals plus a source empty-manifest control. Document the two verification contexts. No new verifier or dependency.
  - **Verify**:
    ```bash
    python3 -B -m unittest tests.test_module_storage tests.test_module_mcp tests.test_portable_packaging -v
    python3 -B scripts/gate.py test
    python3 -B scripts/gate.py leak
    python3 -B cli/launch.py --help
    python3 -m py_compile cli/launch.py cli/verify_bundle.py tests/test_module_storage.py
    ```
  - **Done when**: An unchanged assembled package starts with --verify; tampered/missing immutable files and missing/empty manifests refuse before serving. Recorded source-checkout verification still uses the legacy checksum contract and refuses an empty template. Baseline and independent review outcomes are explicit.
  - **Do not**: Relax hashes, HTTP controls, source provenance or hosted gates; modify another track, native versions or workflows; perform a push or merge.

- [x] T4 Receive independent review and hosted acceptance. (AC4)
  - All 14 required checks passed on `835deb1e2d89b8745e4f7fe4201898f3d15643c0`. Independent findings were repaired and reviewed. PR #114 merged at `487b3eda7d9202eec3db552230309f8c4a55daf1`.
  - **Files**: This track's plan, metadata and evidence only.
  - **Change**: Parent records exact-head reviewer findings, required checks and integration disposition.
  - **Verify**: Read the published commit's required checks and independent review evidence; distinguish hosted runner acceptance from target-account acceptance.
  - **Done when**: Required exact-head checks pass and independent findings are resolved.
  - **Do not**: Infer approval or target-device acceptance from local tests.
