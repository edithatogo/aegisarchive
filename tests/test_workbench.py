from contextlib import closing
import importlib.util
import json
from pathlib import Path
import subprocess
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('workbench', ROOT / 'workbench.py')
workbench = importlib.util.module_from_spec(spec); spec.loader.exec_module(workbench)


class Integration(unittest.TestCase):
    @unittest.skipIf(sys.platform=='win32','synthetic POSIX executable transport only')
    def test_dispatches_rust4pm_stats_and_withholds_mismatched_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory); data=base/'data'; exe=base/'fake-r4pm'
            def call(*args):
                return subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),*args],
                    capture_output=True,text=True,timeout=30)
            result=call('run','motion','--','analyse',str(ROOT/'modules/aegis-motion/fixtures/synthetic.json'),'--run-id','source')
            self.assertEqual(result.returncode,0,result.stderr+result.stdout)
            source=data/'motion/source/events.ocel.json'
            expected={'event_type_counts':{'task_start':2,'observation':6,'handoff':1,'task_complete':2},
                      'object_type_counts':{'case':1,'task':2,'actor':2}}
            for name,counts,code in [('verified',expected,0),('mismatch',{**expected,'event_type_counts':{'observation':0}},2)]:
                exe.write_text('#!'+sys.executable+'\nimport sys\nassert sys.argv[1:3]==["ocel_type_stats","--ocel"]\nopen(sys.argv[4],"w").write('+repr(json.dumps(counts))+')\n')
                exe.chmod(0o700)
                result=call('run','motion','--','rust4pm-stats',str(source),'--executable',str(exe),
                            '--sha256',workbench.sha256(exe),'--run-id',name)
                self.assertEqual(result.returncode,code,result.stderr+result.stdout)
                if code==0:
                    receipt=json.loads(result.stdout); path=data/'motion'/name/'rust4pm-stats.json'
                    self.assertEqual(workbench.sha256(path),receipt['sha256'][path.name])
                    self.assertEqual(json.loads(path.read_text())['result'],expected)
                else: self.assertFalse((data/'motion'/name).exists())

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
            download = source / 'service-guide.txt'
            download.write_bytes(b'Fictional switchboard extension for the portal pilot.\r\n')
            portal_url = 'https://portal.example.test/document?id=guide'
            imported = call('run', 'knowledge', '--', '--collection', 'portal-pilot',
                            'import-browser-download', str(download), '--source-url', portal_url,
                            '--captured-at', '2026-01-01T10:00:00+10:00')
            capture = imported['capture']
            hit, = call('run', 'knowledge', '--', '--collection', 'portal-pilot',
                        'search', 'switchboard')['hits']
            self.assertEqual(hit['uri'], portal_url)
            self.assertEqual(hit['revision'], imported['revision'])
            self.assertEqual(hit['browser_capture'], capture)
            self.assertEqual((data / 'knowledge/portal-pilot' / capture['original_path']).read_bytes(),
                             download.read_bytes())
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

    def test_selected_cross_module_evidence_and_federated_search(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory); data=base/'data'
            def call(*args, expected=0):
                r=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),*args],
                    capture_output=True,text=True,timeout=30)
                self.assertEqual(r.returncode,expected,r.stderr+r.stdout)
                return json.loads(r.stdout) if r.returncode==0 else r.stderr+r.stdout
            motion=call('run','motion','--','analyse',str(ROOT/'modules/aegis-motion/fixtures/synthetic.json'),'--run-id','demo')
            receipt=base/'motion-receipt.json';receipt.write_text(json.dumps(motion))
            indexed=call('index-evidence','--collection','selected','--observed-at','2026-01-01T00:00:00Z','--motion-receipt',str(receipt))
            self.assertGreater(indexed['records'],0)
            self.assertTrue(call('index-evidence','--collection','selected','--observed-at','2026-01-01T00:00:00Z','--motion-receipt',str(receipt))['replayed'])
            report=Path(motion['directory'])/'report.json';report.write_text('{}')
            self.assertIn('motion_receipt_hash_mismatch',call('index-evidence','--collection','selected','--observed-at','2026-01-01T00:00:00Z','--motion-receipt',str(receipt),expected=2))
            workspace=base/'workspace';workspace.mkdir();plan_path=base/'plan.json'
            plan=call('run','forge','--','plan','--workspace',str(workspace),'--output',str(plan_path),'--',sys.executable,'-c','pass')
            call('run','forge','--','run',str(plan_path),'--execute','--expect-plan',plan['plan_id'])
            call('index-evidence','--collection','selected','--observed-at','2026-01-01T00:00:00Z','--forge-plan-id',plan['plan_id'])
            selected=base/'files';selected.mkdir();(selected/'private.txt').write_text('private sentinel')
            call('run','knowledge','--','--collection','not-selected','scan',str(selected),'--observed-at','2026-01-01T00:00:00Z')
            result=call('search','succeeded','--collection','selected')
            self.assertEqual([x['scope'] for x in result['scopes']],['knowledge:selected'])
            self.assertEqual(result['scopes'][0]['hits'][0]['uri'],'urn:aegis:forge:'+plan['plan_id'])
            self.assertFalse(call('search','private sentinel','--collection','selected')['scopes'][0]['hits'])

    def test_motion_recording_health_and_selected_comparison_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory); data=base/'data'
            def call(*args, expected=0):
                r=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),*args],
                    capture_output=True,text=True,timeout=30)
                self.assertEqual(r.returncode,expected,r.stderr+r.stdout)
                return json.loads(r.stdout)
            source=base/'session.json'; doc=json.loads((ROOT/'modules/aegis-motion/fixtures/synthetic.json').read_text())
            doc['snapshot_at']=doc['events'][-1]['at']; source.write_text(json.dumps(doc))
            reference=base/'reference.json'; reference.write_text(json.dumps({'schema_version':'aegis-motion-reference/1','cases':['request-1'],'activities':['Review request','File result']}))
            saved=call('run','motion','--','record',str(source),'--session','study','--expect-revision','none')
            result=call('run','motion','--','analyse-session','study','--expect-revision',saved['revision'],'--reference',str(reference),'--run-id','compared')
            receipt=base/'receipt.json';receipt.write_text(json.dumps(result))
            call('index-evidence','--collection','selected','--observed-at','2026-11-28T09:23:00Z','--motion-receipt',str(receipt))
            hits=call('search','sequence comparison','--collection','selected')['scopes'][0]['hits']
            self.assertTrue(any('sequence comparison' in h['title'].lower() for h in hits),hits)
            ledger=data/'motion-sessions/study.sqlite3'; before=ledger.read_bytes()
            health=call('maintain')['motion_sessions']
            self.assertTrue(health[0]['health']['ok']);self.assertEqual(ledger.read_bytes(),before)
            with closing(sqlite3.connect(ledger)) as db, db:
                db.execute("update revisions set document='{}'")
            damaged=ledger.read_bytes()
            report=call('maintain','--repair-derived',expected=2)
            self.assertTrue(any(x['kind']=='motion_session_health' for x in report['findings']))
            self.assertEqual(ledger.read_bytes(),damaged)

    def test_forge_timing_exchange_and_ledger_health(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory); data=base/'data'; workspace=base/'workspace';workspace.mkdir()
            def call(*args, expected=0):
                r=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),*args],capture_output=True,text=True,timeout=30)
                self.assertEqual(r.returncode,expected,r.stderr+r.stdout)
                return json.loads(r.stdout)
            path=base/'plan.json'
            plan=call('run','forge','--','plan','--workspace',str(workspace),'--output',str(path),'--',sys.executable,'-c','pass')
            call('run','forge','--','run',str(path),'--execute','--expect-plan',plan['plan_id'])
            event=call('run','forge','--','receipt-event',plan['plan_id'])
            attempt=call('run','forge','--','receipt-motion',plan['plan_id'])
            self.assertEqual(attempt['provenance']['receipt_sha256'],event['id'])
            source=base/'attempt.json';source.write_text(json.dumps(attempt))
            call('run','motion','--','analyse',str(source),'--run-id','automation-attempt')
            report=json.loads((data/'motion/automation-attempt/report.json').read_text())
            self.assertEqual(report['global_active_seconds'],0)
            self.assertEqual(report['tasks'][0]['active_seconds'],0)
            self.assertIn('Automated command attempt',report['tasks'][0]['label'])
            call('index-evidence','--collection','selected','--observed-at','2026-11-28T12:00:00Z','--forge-plan-id',plan['plan_id'])
            hit=call('search','Forge operation succeeded','--collection','selected')['scopes'][0]['hits'][0]
            self.assertIn('elapsed_seconds',hit['excerpt'])
            with closing(sqlite3.connect(data/'knowledge/selected/state.sqlite3')) as db:
                stored=json.loads(db.execute('SELECT payload FROM records WHERE id=?',(hit['id'],)).fetchone()[0])
            self.assertEqual(stored['metadata']['receipt_sha256'],event['id'])
            ledger=data/'forge/operations.sqlite';before=ledger.read_bytes()
            health=call('maintain')['forge_ledger']
            self.assertTrue(health['ok']);self.assertEqual(health['operations'],1)
            self.assertEqual(ledger.read_bytes(),before)
            with closing(sqlite3.connect(ledger)) as db, db:
                db.execute("update operations set receipt='{}'")
            damaged=ledger.read_bytes()
            report=call('maintain','--repair-derived',expected=2)
            self.assertFalse(report['forge_ledger']['ok'])
            self.assertEqual(ledger.read_bytes(),damaged)

    def test_federated_archive_uses_current_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);data=base/'data';archive=data/'aegisarchive';archive.mkdir(parents=True)
            db=archive/'catalogue.sqlite'
            script="""from portable.document_catalogue import Catalogue
from portable.document_search import SearchIndex
from portable.document_extract import extract
import sys
c=Catalogue(sys.argv[1]); r=c.register('https://example.invalid/source',b'archiveneedle','text/plain',handling='public'); print(r)
SearchIndex(c).add(extract(b'archiveneedle'),r['source_id'],r['revision_id']);c.close()
"""
            r=subprocess.run([sys.executable,'-B','-c',script,str(db)],cwd=ROOT/'modules/aegisarchive',capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            def search():
                p=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),'search','archiveneedle','--archive-catalogue',str(db)],capture_output=True,text=True,timeout=30)
                self.assertEqual(p.returncode,0,p.stderr+p.stdout);return json.loads(p.stdout)
            self.assertEqual(len(search()['scopes'][0]['hits']),1)
            script="from portable.document_catalogue import Catalogue,source_identity;import sys;c=Catalogue(sys.argv[1]);c.set_handling(source_identity('https://example.invalid/source'),'revoked',reason='synthetic withdrawal');c.close()"
            r=subprocess.run([sys.executable,'-B','-c',script,str(db)],cwd=ROOT/'modules/aegisarchive',capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(search()['scopes'][0]['hits'],[])

    def test_federated_search_refuses_linked_archive_root(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            data = base / 'data'
            data.mkdir()
            outside = base / 'outside'
            outside.mkdir()
            catalogue = outside / 'catalogue.sqlite'
            catalogue.touch()
            archive = data / 'aegisarchive'
            if sys.platform == 'win32':
                link = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(archive), str(outside)],
                                      capture_output=True, text=True, timeout=30)
                self.assertEqual(link.returncode, 0, link.stderr + link.stdout)
                self.assertTrue(archive.is_junction())
            else:
                archive.symlink_to(outside, target_is_directory=True)
            with patch.object(workbench, 'child_json', return_value={'hits': []}) as search:
                with self.assertRaisesRegex(ValueError, 'selected_archive_catalogue_unavailable'):
                    workbench.selected_search(data, 'needle', [], [str(catalogue)], 1)
                search.assert_not_called()

    def test_explicit_derived_repair_does_not_modify_authoritative_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory); data=base/'data'; source=base/'files';source.mkdir();(source/'one.txt').write_text('needle')
            def call(*args, expected=0):
                r=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),*args],capture_output=True,text=True,timeout=30)
                self.assertEqual(r.returncode,expected,r.stderr+r.stdout)
                return json.loads(r.stdout)
            call('run','knowledge','--','--collection','test','scan',str(source),'--observed-at','2026-01-01T00:00:00Z')
            db=sqlite3.connect(data/'knowledge/test/state.sqlite3')
            before={t:db.execute('SELECT * FROM '+t).fetchall() for t in ('records','versions','checkpoints','batches')}
            db.execute('DELETE FROM lexical_index');db.commit();db.close()
            report=call('maintain',expected=2)
            self.assertTrue(any(x['kind']=='derived_index_inconsistent' for x in report['findings']))
            fixed=call('maintain','--repair-derived')
            self.assertEqual(len(fixed['derived_repairs']),1)
            db=sqlite3.connect(data/'knowledge/test/state.sqlite3')
            self.assertEqual({t:db.execute('SELECT * FROM '+t).fetchall() for t in before},before);db.close()
            self.assertEqual(len(call('search','needle','--collection','test')['scopes'][0]['hits']),1)

    def test_corrupt_authoritative_health_is_retained_and_never_repaired(self):
        with tempfile.TemporaryDirectory() as directory:
            data=Path(directory)/'data'
            owner=workbench.module_owner('knowledge')
            collection=owner.Collection(data,'test',workbench.archive_root())
            try:
                collection.ingest(owner.new_batch(collection,'fixture',[{'id':'a','uri':'urn:fixture:a','title':'A','text':'original','kind':'note'}],'2026-01-01T00:00:00Z'))
                with collection.db:
                    collection.db.execute("UPDATE records SET payload=json_set(payload,'$.text','damaged')")
            finally:
                collection.close()
            path=data/'knowledge/test/state.sqlite3'; before=path.read_bytes()
            # The production parent tests separately require an immutable clean checkout.
            with patch.object(workbench,'doctor',return_value={'suite':{'ok':True,'failures':[]}}):
                report=workbench.maintain(data,repair_derived=True)
            self.assertEqual(report['collections'][0]['health']['authoritative']['current_row_mismatches'],1)
            self.assertEqual(report['derived_repairs'],[])
            self.assertEqual(path.read_bytes(),before)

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
