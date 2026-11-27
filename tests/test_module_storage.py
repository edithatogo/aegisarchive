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
