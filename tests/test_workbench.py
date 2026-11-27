import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('workbench', ROOT / 'workbench.py')
workbench = importlib.util.module_from_spec(spec); spec.loader.exec_module(workbench)


class Integration(unittest.TestCase):
    def test_synthetic_knowledge_motion_and_exactly_once_command(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); data = base / 'private-data'; source = base / 'selected'; source.mkdir()
            (source / 'record.txt').write_text('A cited synthetic observation about review time.')
            def call(*args):
                process = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'workbench.py'),
                    '--data-root', str(data), *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
                self.assertEqual(process.returncode, 0, process.stderr + process.stdout)
                return json.loads(process.stdout)
            imported = call('run', 'knowledge', '--', '--collection', 'acceptance', 'scan', str(source),
                            '--observed-at', '2026-01-01T00:00:00Z')
            self.assertTrue(imported['complete'])
            hits = call('run', 'knowledge', '--', '--collection', 'acceptance', 'search', 'observation')['hits']
            self.assertEqual(hits[0]['uri'], (source / 'record.txt').as_uri())
            self.assertTrue(hits[0]['revision'])
            calendar = ROOT / 'modules/aegis-knowledge/examples/calendar-page.json'
            call('run', 'knowledge', '--', '--collection', 'acceptance', 'import-graph-page', str(calendar))
            proposals = call('run', 'knowledge', '--', '--collection', 'acceptance', 'propose')
            self.assertEqual(proposals['applied'], 0)
            self.assertTrue(any(item['kind'] == 'calendar_conflict' for item in proposals['proposals']))
            motion = call('run', 'motion', '--', 'analyse', str(ROOT / 'modules/aegis-motion/fixtures/synthetic.json'), '--run-id', 'acceptance')
            self.assertEqual(motion['status'], 'complete')
            self.assertTrue((data / 'motion/acceptance/events.ocel.json').is_file())
            workspace = base / 'workspace'; workspace.mkdir()
            (workspace / 'step.py').write_text("from pathlib import Path\np=Path('count.txt')\np.write_text(str(int(p.read_text())+1) if p.exists() else '1')\n")
            plan_path = base / 'plan.json'
            plan = call('run', 'forge', '--', 'plan', '--workspace', str(workspace), '--input', 'step.py',
                        '--output', str(plan_path), '--', sys.executable, 'step.py')
            first = call('run', 'forge', '--', 'run', str(plan_path), '--execute', '--expect-plan', plan['plan_id'])
            second = call('run', 'forge', '--', 'run', str(plan_path), '--execute', '--expect-plan', plan['plan_id'])
            self.assertEqual(first['status'], 'succeeded')
            self.assertFalse(second['execution_attempted'])
            self.assertEqual((workspace / 'count.txt').read_text(), '1')
            database = data / 'knowledge/acceptance/state.sqlite3'
            before = database.read_bytes()
            report = call('maintain', '--cloud-event')
            self.assertEqual(report['specversion'], '1.0')
            self.assertTrue(report['data']['doctor']['suite']['ok'])
            self.assertEqual(database.read_bytes(), before)

    def test_failed_integrity_never_invokes_child(self):
        with patch.object(workbench, 'verify', return_value={'ok': False, 'failures': [{'reason': 'changed'}]}), \
             patch.object(workbench.subprocess, 'run') as run:
            report = workbench.maintain(Path('/nonexistent-synthetic-aegis-data'))
            self.assertEqual(report['doctor']['providers']['status'], 'not_probed_due_to_integrity_failure')
            run.assert_not_called()

    def test_root_option_abbreviations_and_application_data_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            for option in ('--data-root', '--data-ro', '--d', '--data-ro=elsewhere'):
                process = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'workbench.py'),
                    '--data-root', directory, 'run', 'forge', option, str(ROOT), 'doctor'],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(process.returncode, 2)
                self.assertIn('set_data_root_on_workbench_not_child', process.stderr)
            with self.assertRaisesRegex(ValueError, 'outside_application'):
                workbench.data_root(ROOT / 'state')

    def test_export_inventory_refuses_directory_links_and_escaping_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); bundle = base / 'bundle'; outside = base / 'outside'
            bundle.mkdir(); outside.mkdir(); (outside / 'code.py').write_text('print(1)')
            (bundle / 'module').symlink_to(outside, target_is_directory=True)
            record = {'sha256': workbench.sha256(outside / 'code.py'), 'bytes': (outside / 'code.py').stat().st_size}
            manifest = {'files': {'module/code.py': record}, 'revisions': {}}
            (bundle / 'release-manifest.json').write_text(json.dumps(manifest))
            with patch.object(workbench, 'ROOT', bundle):
                self.assertFalse(workbench.verify()['ok'])
                manifest['files'] = {'../outside/code.py': record}
                (bundle / 'release-manifest.json').write_text(json.dumps(manifest))
                self.assertFalse(workbench.verify()['ok'])


if __name__ == '__main__': unittest.main()
