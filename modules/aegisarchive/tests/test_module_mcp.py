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
