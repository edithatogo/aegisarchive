"""Offline source lifecycle and fail-closed acquisition regressions."""
import importlib.util
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('knowledge', ROOT / 'knowledge.py')
k = importlib.util.module_from_spec(spec); spec.loader.exec_module(k)
ARCHIVE = ROOT.parent / 'aegisarchive'
WHEN = '2026-01-01T00:00:00Z'

class OfflineLifecycle(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name); self.data = self.root / 'data'
        self.files = self.root / 'files'; self.files.mkdir()
        self.c = k.Collection(self.data, 'test', ARCHIVE); self.addCleanup(self.c.close)

    def test_continuation_refuses_inventory_drift(self):
        (self.files / 'b.txt').write_text('beta'); (self.files / 'c.txt').write_text('gamma')
        first = k.scan(self.c, self.files, WHEN, limit=1)
        self.assertTrue(first['has_more'])
        before = self.c.cursor('files:' + self.files.as_uri())
        (self.files / 'a.txt').write_text('alpha')
        with self.assertRaisesRegex(ValueError, 'inventory_changed_use_restart'):
            k.scan(self.c, self.files, WHEN, limit=1)
        self.assertEqual(self.c.cursor('files:' + self.files.as_uri()), before)
        k.scan(self.c, self.files, WHEN, restart=True)
        self.assertEqual([h['uri'] for h in self.c.search('alpha')['hits'] if h['basis']=='ranked'], [(self.files/'a.txt').as_uri()])

    def test_extraction_failure_keeps_previous_revision(self):
        path = self.files / 'a.txt'; path.write_text('retained needle')
        k.scan(self.c, self.files, WHEN)
        before = self.c.search('needle')['hits'][0]
        path.write_text('new bytes')
        class Failed:
            @staticmethod
            def extract(*args, **kwargs): return {'status':'failed', 'text':'', 'reason':'synthetic failure'}
        with patch.object(k, 'archive_module', return_value=Failed):
            result = k.scan(self.c, self.files, WHEN, restart=True)
        self.assertFalse(result['complete'])
        self.assertEqual(result['error_count'], 1)
        self.assertEqual(self.c.search('needle')['hits'][0]['revision'], before['revision'])

    def test_reviewed_withdrawal_is_revision_bound_and_idempotent(self):
        path = self.files / 'a.txt'; path.write_text('initial needle')
        k.scan(self.c, self.files, WHEN)
        hit = self.c.search('needle')['hits'][0]
        path.write_text('updated needle'); k.scan(self.c, self.files, WHEN, restart=True)
        with self.assertRaisesRegex(ValueError, 'withdrawal_revision_conflict'):
            self.c.withdraw(hit['id'], hit['revision'], WHEN)
        current = self.c.search('needle')['hits'][0]
        before = self.c.cursor('files:' + self.files.as_uri())
        result = self.c.withdraw(current['id'], current['revision'], WHEN)
        self.assertEqual(result['tombstones'], 1)
        self.assertFalse(result['checkpoint_advanced'])
        self.assertTrue(self.c.withdraw(current['id'], current['revision'], WHEN)['replayed'])
        self.assertEqual(self.c.cursor('files:' + self.files.as_uri()), before)
        self.assertEqual(self.c.search('needle')['hits'], [])
        self.assertEqual(self.c.db.execute('SELECT count(*) FROM versions').fetchone()[0], 2)
        self.assertEqual(path.read_text(), 'updated needle')

    def test_consistent_sqlite_but_corrupt_source_cannot_seed_repair(self):
        path = self.files / 'a.txt'; path.write_text('original needle')
        k.scan(self.c, self.files, WHEN)
        self.c.db.execute("UPDATE records SET payload=json_set(payload,'$.text','corrupt replacement')")
        self.c.db.commit()
        self.assertEqual(self.c.db.execute('PRAGMA quick_check').fetchall(), [('ok',)])
        self.assertTrue(self.c.index_health()['consistent'])
        self.assertFalse(self.c.health()['ok'])
        before = (self.data/'knowledge'/'test'/'state.sqlite3').read_bytes()
        with self.assertRaisesRegex(ValueError, 'authoritative_database_requires_recovery'):
            self.c.rebuild_index()
        self.assertEqual((self.data/'knowledge'/'test'/'state.sqlite3').read_bytes(), before)

    def test_retrieval_evaluation_is_snapshot_bound_and_measures_graph_tradeoff(self):
        records = [
            {'id':'a','kind':'note','uri':'urn:test:a','title':'A','text':'needle',
             'edges':[{'source':'a','relation':'related','target':'project'}]},
            {'id':'b','kind':'note','uri':'urn:test:b','title':'B','text':'context',
             'edges':[{'source':'b','relation':'related','target':'project'}]},
            {'id':'c','kind':'note','uri':'urn:test:c','title':'C','text':'unrelated',
             'edges':[{'source':'c','relation':'related','target':'project'}]},
        ]
        self.c.ingest(k.new_batch(self.c,'synthetic',records,WHEN))
        labels = {'schema_version':1,'cases':[{'id':'case1','query':'needle','expected':[
            {'id':k.digest(['synthetic',record['id']]),'revision':k.digest(record)} for record in records[:2]]}]}
        before = (self.data/'knowledge'/'test'/'state.sqlite3').read_bytes()
        report=self.c.evaluate(labels,limit=10)
        self.assertEqual(report['cases'][0]['lexical']['recall'],0.5)
        self.assertEqual(report['cases'][0]['lexical']['precision'],1)
        self.assertEqual(report['cases'][0]['graph']['recall'],1)
        self.assertAlmostEqual(report['cases'][0]['graph']['precision'],2/3)
        self.assertEqual(report['cases'][0]['graph']['returned'],3)
        self.assertEqual((self.data/'knowledge'/'test'/'state.sqlite3').read_bytes(),before)
        self.assertEqual(report['snapshot_sha256'],self.c.evaluate(labels,limit=10)['snapshot_sha256'])
        labels['cases'][0]['expected'][0]['revision']='0'*64
        with self.assertRaisesRegex(ValueError,'evaluation_reference_stale_or_out_of_scope'):
            self.c.evaluate(labels,limit=10)

    def test_evaluation_compares_equal_result_budgets_and_no_answer(self):
        records = [
            {'id':'a','kind':'note','uri':'urn:test:a','title':'A','text':'needle',
             'edges':[{'source':'a','relation':'related','target':'project'}]},
            {'id':'b','kind':'note','uri':'urn:test:b','title':'B','text':'context',
             'edges':[{'source':'b','relation':'related','target':'project'}]},
        ]
        self.c.ingest(k.new_batch(self.c,'synthetic',records,WHEN))
        expected=[{'id':k.digest(['synthetic',record['id']]),'revision':k.digest(record)} for record in records]
        labels={'schema_version':1,'cases':[{'id':'context','query':'needle','expected':expected},
            {'id':'no-answer','query':'needle','expected':[]},{'id':'no-hit','query':'absent','expected':[]}]}
        report=self.c.evaluate(labels,limit=1)
        self.assertEqual(report['cases'][0]['graph']['returned'],2)
        self.assertEqual(report['cases'][0]['graph']['at_k']['returned'],1)
        self.assertEqual(report['cases'][0]['graph']['at_k']['recall'],.5)
        self.assertEqual(report['summary']['graph']['at_k']['no_answer_cases'],2)
        self.assertEqual(report['summary']['graph']['at_k']['no_answer_false_retrievals'],1)
        self.assertEqual(report['summary']['graph']['at_k']['mean_reciprocal_rank'],1)

    def cli(self, *args, collection='test', input=None):
        return subprocess.run([sys.executable,'-I','-B',str(ROOT/'knowledge.py'),'--data-root',str(self.data),
            '--collection',collection,'--archive-root',str(ARCHIVE),*args],input=input,capture_output=True,text=True,timeout=15)

    def test_read_only_queries_never_initialize_missing_collection(self):
        for args in [('search','needle'), ('propose',), ('calendar-window',WHEN,'2026-01-02T00:00:00Z')]:
            result = self.cli(*args, collection='missing')
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertFalse((self.data/'knowledge'/'missing').exists())
        before = (self.data/'knowledge'/'test'/'state.sqlite3').read_bytes()
        self.assertEqual(self.cli('search','needle').returncode, 0)
        self.assertEqual((self.data/'knowledge'/'test'/'state.sqlite3').read_bytes(), before)

    def test_browser_download_preserves_exact_bytes_receipt_and_search_reference(self):
        downloaded = self.files / 'Service guide.txt'
        content = b'Synthetic service directory, revision one.\r\n'
        downloaded.write_bytes(content)
        url = 'https://portal.example.test/document?id=guide'
        args = ('import-browser-download', str(downloaded), '--source-url', url,
                '--captured-at', '2026-01-01T10:00:00+10:00')
        process = self.cli(*args)
        self.assertEqual(process.returncode, 0, process.stderr)
        result = json.loads(process.stdout)
        capture = result['capture']
        self.assertEqual(capture['source_url'], url)
        self.assertEqual(capture['captured_at'], '2026-01-01T00:00:00+00:00')
        self.assertEqual(capture['content_sha256'], hashlib.sha256(content).hexdigest())
        self.assertEqual(capture['size'], len(content))
        original = self.c.directory / capture['original_path']
        receipt = self.c.directory / capture['receipt_path']
        self.assertEqual(original.read_bytes(), content)
        self.assertEqual(json.loads(receipt.read_text(encoding='utf-8')), capture)
        self.assertEqual(downloaded.read_bytes(), content)
        hit, = self.c.search('directory')['hits']
        self.assertEqual(hit['id'], result['record_id'])
        self.assertEqual(hit['uri'], url)
        self.assertEqual(hit['browser_capture'], capture)

        replay = self.cli(*args)
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertTrue(json.loads(replay.stdout)['replayed'])
        downloaded.write_bytes(b'Synthetic replacement content')
        conflict = self.cli(*args)
        self.assertEqual(conflict.returncode, 2)
        self.assertIn('browser_capture_conflict', conflict.stderr)
        self.assertEqual(original.read_bytes(), content)
        self.assertEqual(len(self.c.active()), 1)

        later = self.cli(*args[:-1], '2026-01-02T10:00:00+10:00')
        self.assertEqual(later.returncode, 0, later.stderr)
        self.assertNotEqual(json.loads(later.stdout)['record_id'], result['record_id'])
        self.assertEqual(original.read_bytes(), content)

        downloaded.write_bytes(content)
        original.write_bytes(b'Intentionally damaged test copy')
        damaged = self.cli(*args)
        self.assertEqual(damaged.returncode, 2)
        self.assertIn('browser_capture_integrity_error', damaged.stderr)
        self.assertEqual(original.read_bytes(), b'Intentionally damaged test copy')

    def test_browser_download_rejects_links_incomplete_files_and_credential_urls(self):
        downloaded = self.files / 'complete.txt'
        downloaded.write_text('Synthetic portal content')
        link = self.files / 'link.txt'
        link.symlink_to(downloaded)
        partial = self.files / 'complete.txt.crdownload'
        partial.write_text('Synthetic incomplete content')
        userinfo = ":".join(("fixture-user", "fixture-pass"))
        credential_url = f"https://{userinfo}@portal.example.test/doc"
        cases = (
            (link, 'https://portal.example.test/doc', WHEN, 'symlink_source_refused'),
            (partial, 'https://portal.example.test/doc', WHEN, 'completed_browser_download_required'),
            (downloaded, 'file:///redirect', WHEN, 'invalid_browser_source_url'),
            (downloaded, credential_url, WHEN, 'invalid_browser_source_url'),
            (downloaded, 'https://portal.example.test/doc?%73ig=fixture', WHEN, 'invalid_browser_source_url'),
            (downloaded, 'https://portal.example.test/doc', '2026-01-01T00:00:00', 'timezone_required'),
        )
        for path, url, captured_at, reason in cases:
            with self.subTest(reason=reason, url=url):
                process = self.cli('import-browser-download', str(path), '--source-url', url,
                                   '--captured-at', captured_at)
                self.assertEqual(process.returncode, 2)
                self.assertIn(reason, process.stderr)
                self.assertNotIn(url, process.stderr)
        directory = self.c.directory / 'browser-downloads'
        self.assertFalse(directory.exists() and any(directory.iterdir()))
        self.assertEqual(self.c.active(), {})

    def test_browser_download_retains_original_if_extraction_fails_and_can_retry(self):
        downloaded = self.files / 'Guide.txt'
        downloaded.write_bytes(b'Synthetic policy procedures.')
        url = 'https://portal.example.test/document/guide'
        with patch.object(k, 'extract_file', return_value={'status': 'failed', 'reason': 'synthetic failure'}):
            failed = k.import_browser_download(self.c, downloaded, url, WHEN)
        self.assertFalse(failed['ok'])
        self.assertEqual(failed['extraction_reason'], 'synthetic failure')
        self.assertEqual((self.c.directory / failed['capture']['original_path']).read_bytes(),
                         downloaded.read_bytes())
        self.assertEqual(self.c.active(), {})
        imported = k.import_browser_download(self.c, downloaded, url, WHEN)
        self.assertEqual(imported['capture'], failed['capture'])
        self.assertEqual(imported['extraction'], 'complete')
        self.assertEqual(self.c.search('procedures')['hits'][0]['uri'], url)

    def test_browser_download_byte_preservation_uses_no_text_extraction_above_limit(self):
        downloaded = self.files / 'Long guide.txt'
        downloaded.write_bytes(b'Synthetic content beyond the extraction limit.')
        with patch.object(k, 'MAX_BYTES', 16):
            imported = k.import_browser_download(self.c, downloaded, 'https://portal.example.test/doc', WHEN)
        self.assertEqual(imported['extraction'], 'unsupported')
        self.assertEqual(imported['extraction_reason'], 'size_limit')
        self.assertEqual((self.c.directory / imported['capture']['original_path']).read_bytes(),
                         downloaded.read_bytes())
        self.assertEqual(self.c.search('guide')['hits'][0]['excerpt'], '')

    def test_deferred_live_providers_refused_before_reading_profile_or_creating_state(self):
        for cmd in ['sync-gmail','sync-google-calendar','sync-graph']:
            result = self.cli(cmd, str(self.root/'missing-profile.json'),'--observed-at',WHEN,collection='remote',input='')
            self.assertEqual(result.returncode, 2)
            self.assertIn('live_provider_deferred', result.stderr)
            self.assertFalse((self.data/'knowledge'/'remote').exists())

if __name__ == '__main__': unittest.main()
