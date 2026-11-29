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
            base = Path(temporary).resolve()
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
                    [sys.executable, '-I', str(bundle / 'app/cli/launch.py'),
                     '--verify', '--no-browser', '--port', str(port), '--data-root', str(data_root)],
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

    def test_verified_launch_refuses_changed_missing_and_empty_package_manifests(self):
        for fault in ('changed_file', 'missing_file', 'missing_manifest', 'empty_manifest'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary); bundle = base / 'package with spaces'
                manifest = assemble(ROOT, bundle)
                page = bundle / 'app/web/index.html'
                if fault == 'changed_file':
                    page.write_bytes(page.read_bytes() + b'\n<!-- synthetic change -->\n')
                elif fault == 'missing_file':
                    page.unlink()
                elif fault == 'missing_manifest':
                    (bundle / 'manifest.json').unlink()
                    # A valid legacy subset must not replace missing package verification.
                    (bundle / 'app/CHECKSUMS.sha256').write_text(
                        manifest['files']['app/web/index.html']['sha256'] + '  web/index.html\n')
                else:
                    (bundle / 'manifest.json').write_text('{}\n')
                with socket.socket() as probe:
                    probe.bind(('127.0.0.1', 0))
                    port = probe.getsockname()[1]
                try:
                    result = subprocess.run(
                        [sys.executable, '-I', '-B', str(bundle / 'app/cli/launch.py'),
                         '--verify', '--no-browser', '--port', str(port), '--data-root', str(base / 'data')],
                        cwd=base, capture_output=True, text=True, timeout=2)
                except subprocess.TimeoutExpired:
                    self.fail('Invalid package started serving instead of refusing verification')
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('Bundle integrity verification failed', result.stdout)
                self.assertFalse((base / 'data').exists())

    def test_empty_source_checksum_template_is_not_verification(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); manifest = root / 'CHECKSUMS.sha256'
            manifest.write_text('# Empty source template\n')
            result = subprocess.run(
                [sys.executable, '-I', '-B', str(ROOT / 'cli/verify_bundle.py'),
                 '--manifest', str(manifest), '--root', str(root)],
                capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('Manifest contains no entries', result.stdout)


if __name__ == '__main__':
    unittest.main()
