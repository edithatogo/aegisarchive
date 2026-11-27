# Implementation plan

## Status: IN PROGRESS

Owner: /root/repo_boundary_review. Branch: codex/aegis-module-composition-20261128. Parent coordinates publication.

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

- [ ] T2 Make isolated MCP startup and lifecycle discovery coherent. (AC3, AC4)
  - **Files**: mcp/server.py; tests/test_module_mcp.py (new); docs/MODULE_INTEGRATION.md (new); this track's metadata and evidence.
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

- [ ] T3 Receive independent review and hosted acceptance. (AC4)
  - **Files**: This track's plan, metadata and evidence only.
  - **Change**: Parent records exact-head reviewer findings, required checks and integration disposition.
  - **Verify**: Read the published commit's required checks and independent review evidence; distinguish hosted runner acceptance from target-account acceptance.
  - **Done when**: Required exact-head checks pass and independent findings are resolved.
  - **Do not**: Infer approval or target-device acceptance from local tests.
