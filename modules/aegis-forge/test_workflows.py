"""Synthetic workflows; no external account, agent or personal project."""
from contextlib import closing
import copy
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import forge


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.work = self.root / 'workspace with spaces'
        self.work.mkdir()
        self.data = self.root / 'data'

    def plan(self, code, inputs=()):
        return forge.make_plan(self.work, [sys.executable, '-c', code], inputs)

    def run_workflow(self, workflow):
        return forge.execute_workflow(workflow, execute=True, expected=workflow['workflow_id'], data_root=self.data)

    def test_ordered_workflow_reuses_success_and_stops_on_failure(self):
        first = self.plan("from pathlib import Path; p=Path('count'); p.write_text(str(int(p.read_text())+1) if p.exists() else '1')")
        fail = self.plan('raise SystemExit(9)')
        last = self.plan("from pathlib import Path; Path('forbidden').touch()")
        workflow = forge.make_workflow([first, fail, last])
        self.assertFalse(self.data.exists())
        self.assertEqual(forge.execute_workflow(workflow, data_root=self.data)['status'], 'dry_run')
        self.assertFalse(self.data.exists())
        with self.assertRaises(forge.ForgeError):
            forge.execute_workflow(workflow, execute=True, data_root=self.data)
        altered = copy.deepcopy(workflow); altered['steps'].reverse()
        with self.assertRaises(forge.ForgeError):
            forge.execute_workflow(altered, execute=True, expected=workflow['workflow_id'], data_root=self.data)
        result = self.run_workflow(workflow)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual([r['status'] for r in result['receipts']], ['succeeded', 'failed'])
        result = self.run_workflow(workflow)
        self.assertTrue(all(r['duplicate'] for r in result['receipts']))
        self.assertEqual((self.work / 'count').read_text(), '1')
        self.assertFalse((self.work / 'forbidden').exists())
        with self.assertRaises(forge.ForgeError):
            forge.make_workflow([first, first])

    def test_preflight_and_binding_changes_during_execution(self):
        selected = self.work / 'input'; selected.write_text('original')
        edit = self.plan("from pathlib import Path; Path('input').write_text('changed')")
        next_plan = self.plan("from pathlib import Path; Path('forbidden').touch()", ['input'])
        workflow = forge.make_workflow([edit, next_plan])
        selected.write_text('changed before review')
        with self.assertRaises(forge.ForgeError): self.run_workflow(workflow)
        self.assertFalse(self.data.exists())
        selected.write_text('original')
        result = self.run_workflow(workflow)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['receipts'][0]['status'], 'succeeded')
        self.assertFalse((self.work / 'forbidden').exists())

    def test_selected_receipt_timing_health_and_ambiguous_hold(self):
        self.assertEqual(forge.ledger_health(self.data)['status'], 'not_initialized')
        self.assertFalse(self.data.exists())
        plan = self.plan('pass')
        receipt = forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)
        self.assertGreaterEqual(receipt['elapsed_seconds'], 0)
        self.assertLessEqual(receipt['started_at'], receipt['finished_at'])
        event = forge.receipt_event(plan['plan_id'], self.data)
        self.assertEqual(event['specversion'], '1.0')
        self.assertEqual(event['data']['plan_id'], plan['plan_id'])
        self.assertNotIn('argv', event['data'])
        motion = forge.motion_document(plan['plan_id'], self.data)
        self.assertEqual([e['kind'] for e in motion['events']], ['task_start', 'task_complete'])
        self.assertTrue(all(e['actor'] == 'forge-runtime' for e in motion['events']))
        path = self.data / 'forge' / 'operations.sqlite'
        ambiguous = self.plan('print("synthetic")')
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('INSERT INTO operations VALUES (?, ?)', (ambiguous['plan_id'], json.dumps({'plan_id': ambiguous['plan_id'], 'status': 'running_or_interrupted', 'execution_attempted': False, 'returncode': None})))
        before = path.read_bytes()
        health = forge.ledger_health(self.data)
        self.assertTrue(health['ok']); self.assertEqual(health['review_required'], 1)
        self.assertEqual(path.read_bytes(), before)
        with self.assertRaises(forge.ForgeError): forge.motion_document(ambiguous['plan_id'], self.data)
        last = self.plan("from pathlib import Path; Path('forbidden').touch()")
        self.assertEqual(self.run_workflow(forge.make_workflow([ambiguous, last]))['status'], 'blocked')
        self.assertFalse((self.work / 'forbidden').exists())
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('UPDATE operations SET receipt=? WHERE id=?', ('{}', plan['plan_id']))
        before = path.read_bytes()
        self.assertFalse(forge.ledger_health(self.data)['ok'])
        with self.assertRaises(forge.ForgeError): forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)
        self.assertEqual(path.read_bytes(), before)

    def test_script_and_environment_plans_bind_reviewed_inputs(self):
        script = self.work / 'browser.mjs'; script.write_text('console.log("synthetic");')
        plan = forge.script_plan(self.work, 'playwright', sys.executable, 'browser.mjs')
        self.assertEqual(plan['argv'][-1], 'browser.mjs')
        self.assertIn('browser.mjs', plan['inputs'])
        script.write_text('changed')
        with self.assertRaises(forge.ForgeError): forge.execute_plan(plan, data_root=self.data)
        with self.assertRaises(forge.ForgeError): forge.script_plan(self.work, 'playwright', sys.executable, '../outside.mjs')
        (self.work / 'pyproject.toml').write_text('[project]\nname="fixture"\nversion="0.0.0"\n')
        (self.work / 'uv.lock').write_text('version = 1\n')
        env = forge.environment_plan(self.work, sys.executable, sys.executable)
        self.assertEqual(set(env['inputs']), {'pyproject.toml', 'uv.lock'})
        self.assertIn('--offline', env['argv']); self.assertIn('--locked', env['argv']); self.assertIn('--no-python-downloads', env['argv'])
        self.assertFalse(self.data.exists())

    def test_existing_empty_or_malformed_ledger_is_not_reinitialized(self):
        path = self.data / 'forge' / 'operations.sqlite'
        path.parent.mkdir(parents=True); path.touch()
        before = path.read_bytes()
        plan = self.plan("from pathlib import Path; Path('forbidden').touch()")
        self.assertFalse(forge.ledger_health(self.data)['ok'])
        with self.assertRaises((forge.ForgeError, sqlite3.Error)):
            forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.work / 'forbidden').exists())

    def test_offline_uv_sync_with_existing_interpreter(self):
        uv = shutil.which('uv')
        if uv is None:
            self.skipTest('uv capability unavailable')
        from unittest.mock import patch
        with patch.dict('os.environ', {'UV_CACHE_DIR': str(self.root/'cache'), 'UV_PYTHON_DOWNLOADS': 'never'}):
            (self.work/'pyproject.toml').write_text('[project]\nname="fixture"\nversion="0.0.0"\nrequires-python=">=3.11"\ndependencies=[]\n')
            subprocess.run([uv, 'lock', '--offline', '--no-python-downloads', '--python', sys.executable], cwd=self.work,
                           check=True, capture_output=True, timeout=20)
            lock = (self.work/'uv.lock').read_bytes()
            plan = forge.environment_plan(self.work, uv, sys.executable)
            self.assertEqual(forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)['status'], 'succeeded')
            self.assertEqual((self.work/'uv.lock').read_bytes(), lock)
            self.assertTrue((self.work/'.venv'/'pyvenv.cfg').is_file())

    def test_worktree_and_review_use_exact_commit_and_preserve_original(self):
        git = shutil.which('git')
        if git is None:
            self.skipTest('Git capability unavailable')
        def run(*args):
            return subprocess.run([git, '-C', str(self.work), *args], check=True, capture_output=True, text=True).stdout.strip()
        run('init'); run('config','user.email','fixture@example.invalid'); run('config','user.name','Fixture')
        (self.work/'fixture.txt').write_text('base'); run('add','fixture.txt'); run('commit','-m','fixture')
        head = run('rev-parse','HEAD')
        (self.work/'fixture.txt').write_text('uncommitted original')
        target = self.root / 'detached checkout'
        plan = forge.worktree_plan(self.work, git, head, target)
        self.assertFalse(target.exists())
        target.mkdir()
        with self.assertRaises(forge.ForgeError):
            forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)
        self.assertEqual(list(target.iterdir()), [])
        target.rmdir()
        self.assertEqual(forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)['status'], 'succeeded')
        self.assertEqual((target/'fixture.txt').read_text(), 'base')
        self.assertEqual((self.work/'fixture.txt').read_text(), 'uncommitted original')
        (target/'fixture.txt').write_text('edited')
        (target/'untracked.txt').write_text('new')
        report = forge.review_workspace(target, git)
        self.assertEqual(report['head'], head); self.assertEqual(report['changed_entries'], 2)
        self.assertTrue(report['detached']); self.assertFalse(report['published'])
        self.assertEqual(run('rev-parse','HEAD'), head)
        with self.assertRaises(forge.ForgeError): forge.worktree_plan(self.work, git, 'HEAD', self.root/'another')
        with self.assertRaises(forge.ForgeError): forge.worktree_plan(self.work, git, head, target)


if __name__ == '__main__': unittest.main()
