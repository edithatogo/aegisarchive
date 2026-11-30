"""Synthetic local acceptance: larger collections, scoped acquisition and reviewed evidence."""
import importlib.util
import base64
import sys
import subprocess
from email.message import EmailMessage
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('knowledge', ROOT / 'knowledge.py')
k = importlib.util.module_from_spec(spec); spec.loader.exec_module(k)
ARCHIVE = ROOT.parent / 'aegisarchive'
WHEN = '2026-01-01T00:00:00Z'


def note(i, text='ordinary', edges=()):
    return {'id': str(i), 'kind': 'note', 'uri': 'urn:test:' + str(i), 'title': str(i),
            'text': text, 'edges': list(edges)}


class Extended(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.c = k.Collection(self.root / 'data', 'test', ARCHIVE); self.addCleanup(self.c.close)

    def test_large_index_search_withdrawal_revision_and_rebuild(self):
        edge = {'source': 'note:large', 'relation': 'project', 'target': 'shared'}
        self.c.ingest(k.new_batch(self.c, 'large', [note(i) for i in range(2000)], WHEN))
        self.c.ingest(k.new_batch(self.c, 'large', [note(2000, 'rareneedle', [edge]),
            note(2001, 'context', [dict(edge, source='note:context')])], WHEN))
        hits = self.c.search('rareneedle')['hits']
        self.assertEqual({h['uri'] for h in hits}, {'urn:test:2000', 'urn:test:2001'})
        self.c.ingest(k.new_batch(self.c, 'large', [note(2000, 'revisedneedle', [edge])], WHEN,
                                      removed=['2001']))
        self.assertEqual(self.c.search('rareneedle')['hits'], [])
        self.assertEqual(len(self.c.search('revisedneedle')['hits']), 1)
        self.c.db.execute('DELETE FROM lexical_index'); self.c.db.commit()
        self.assertFalse(self.c.health()['lexical_index']['consistent'])
        with self.assertRaisesRegex(ValueError,'index_incomplete'):
            self.c.search('revisedneedle')
        self.c.rebuild_index()
        self.assertTrue(self.c.health()['lexical_index']['consistent'])
        self.assertEqual(len(self.c.search('revisedneedle')['hits']), 1)

    def test_missing_file_requires_complete_rescan_and_review(self):
        files = self.root / 'files'; files.mkdir()
        a = files / 'a.txt'; b = files / 'b.txt'; a.write_text('alpha'); b.write_text('beta')
        k.scan(self.c, files, WHEN)
        b.unlink()
        result = k.scan(self.c, files, WHEN, restart=True)
        self.assertTrue(result['complete'])
        self.assertEqual(result['missing_candidates'], 1)
        missing = [p for p in self.c.proposals()['proposals'] if p['kind']=='missing_file_review']
        self.assertEqual(len(missing), 1)
        self.assertTrue(self.c.search('beta')['hits'])
        b.write_text('beta'); k.scan(self.c, files, WHEN, restart=True)
        self.assertFalse(any(p['kind']=='missing_file_review' for p in self.c.proposals()['proposals']))

    def test_graph_scope_and_expiry_preserve_cursor(self):
        profile = {'kind':'email', 'account':'synthetic-account', 'folder':'inbox'}
        calls = []
        def read(url, headers):
            calls.append((url, headers))
            return {'value':[{'id':'m1','subject':'sentinel'}],
                    '@odata.nextLink':url.split('?')[0]+'?$skiptoken=opaque'}
        result = k.sync_graph(self.c, profile, WHEN, read)
        self.assertEqual(result['records'], 1)
        self.assertFalse(result['round_complete'])
        self.assertIn('IdType="ImmutableId"', calls[0][1]['Prefer'])
        before = self.c.cursor(result['source'])
        def wrong_scope(url, headers):
            self.assertEqual(url, before)
            return {'value':[], '@odata.deltaLink':'https://graph.microsoft.com/v1.0/users/another/mailFolders/inbox/messages/delta?token=x'}
        with self.assertRaisesRegex(ValueError, 'graph_scope'):
            k.sync_graph(self.c, profile, WHEN, wrong_scope)
        self.assertEqual(self.c.cursor(result['source']), before)
        def expired(url, headers): raise ValueError('provider_resync_required')
        with self.assertRaisesRegex(ValueError, 'resync_required'):
            k.sync_graph(self.c, profile, WHEN, expired)
        self.assertEqual(self.c.cursor(result['source']), before)
        self.assertEqual(len(self.c.active()), 1)

    def test_google_calendar_page_sync_preserves_initial_token_until_terminal(self):
        profile = {'account':'synthetic-account', 'calendar':'example-calendar'}
        calls=[]
        def sync(params):
            calls.append(params)
            return {'items':[{'id':'e','summary':'Recurring occurrence','start':{'dateTime':'2026-01-01T10:00:00+10:00'},'end':{'dateTime':'2026-01-01T11:00:00+10:00'}}], 'nextSyncToken':'initial'}
        k.sync_google_calendar(self.c, profile, WHEN, sync)
        k.sync_google_calendar(self.c, profile, WHEN, lambda p: (calls.append(p) or {'items':[], 'nextPageToken':'page2'}))
        k.sync_google_calendar(self.c, profile, WHEN, lambda p: (calls.append(p) or {'items':[{'id':'e','status':'cancelled'}], 'nextSyncToken':'new'}))
        self.assertEqual(calls[1]['syncToken'],'initial')
        self.assertEqual(calls[2]['syncToken'],'initial'); self.assertEqual(calls[2]['pageToken'],'page2')
        self.assertEqual(self.c.active(), {})
        self.assertTrue(all(p['singleEvents']=='true' and p['showDeleted']=='true' for p in calls))

    def test_gmail_full_then_history_preserves_baseline_and_tombstone(self):
        profile={'account':'synthetic@example.invalid'}
        message=EmailMessage(); message['Subject']='Synthetic mail'; message.set_content('gmailsentinel')
        raw=base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip('=')
        calls=[]
        def get(path,params):
            calls.append((path,params))
            if path=='profile': return {'emailAddress':profile['account'],'historyId':'100'}
            if path=='messages': return {'messages':[{'id':'m1'}]}
            if path=='messages/m1': return {'id':'m1','raw':raw,'threadId':'t1','labelIds':['INBOX']}
            raise AssertionError(path)
        first=k.sync_gmail(self.c,profile,WHEN,get)
        self.assertEqual(first['next_phase'],'history')
        self.assertEqual(len(self.c.search('gmailsentinel')['hits']),1)
        def history(path,params):
            if path=='profile': return {'emailAddress':profile['account'],'historyId':'200'}
            self.assertEqual(path,'history'); self.assertEqual(params['startHistoryId'],'100')
            return {'history':[{'messagesDeleted':[{'message':{'id':'m1'}}]}],'historyId':'200'}
        second=k.sync_gmail(self.c,profile,WHEN,history)
        self.assertEqual(second['tombstones'],1); self.assertEqual(self.c.search('gmailsentinel')['hits'],[])
        before=self.c.cursor(first['source'])
        with self.assertRaisesRegex(ValueError,'gmail_account_mismatch'):
            k.sync_gmail(self.c,profile,WHEN,lambda p,q:{'emailAddress':'other@example.invalid'})
        self.assertEqual(self.c.cursor(first['source']),before)

    def test_opt_in_archive_binary_provider_retains_explicit_status(self):
        files=self.root/'files';files.mkdir();(files/'synthetic.pdf').write_bytes(b'not-a-real-pdf')
        result=k.scan(self.c,files,WHEN,optional_python=sys.executable)
        if result['extraction_status_counts'].get('failed'):
            self.assertFalse(result['complete']); self.assertEqual(result['error_count'],1)
            self.assertEqual(self.c.active(),{})
        else:
            record=next(iter(self.c.active().values()))
            self.assertEqual(record['metadata']['extraction'],'unsupported')
            self.assertTrue(record['metadata']['extraction_reason'])
            self.assertEqual(record['text'],'')

    def test_provider_cli_rejects_even_supplied_token_without_fetch(self):
        p=self.root/'profile.json';p.write_text(json.dumps({'kind':'email','account':'synthetic','folder':'inbox'}))
        result=subprocess.run([sys.executable,'-I','-B',str(ROOT/'knowledge.py'),'--data-root',str(self.root/'new'),
            '--archive-root',str(ARCHIVE),'sync-graph',str(p),'--observed-at',WHEN],input='synthetic-token\n',capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,2); self.assertIn('live_provider_deferred',result.stderr)
        self.assertFalse((self.root/'new').exists())

    def test_calendar_busy_free_intervals_exclude_transparent_and_cancelled(self):
        def event(i,start,end,**kw):
            return dict(note(i), kind='calendar', metadata={'start':start,'end':end,**kw})
        self.c.ingest(k.new_batch(self.c,'cal',[
            event(1,'2026-01-01T09:00:00+10:00','2026-01-01T10:00:00+10:00'),
            event(2,'2026-01-01T09:30:00+10:00','2026-01-01T11:00:00+10:00'),
            event(3,'2026-01-01T11:00:00+10:00','2026-01-01T12:00:00+10:00', availability='free'),
            event(4,'2026-01-01T12:00:00+10:00','2026-01-01T13:00:00+10:00', cancelled=True)],WHEN))
        report=self.c.calendar_window('2026-01-01T08:00:00+10:00','2026-01-01T13:00:00+10:00',15)
        self.assertEqual(report['busy_seconds'],7200)
        self.assertEqual(report['free_candidate_seconds'],9000)
        self.assertEqual(report['scope'],'observed_collection_not_provider_availability')

    def test_calendar_window_revision_bound_intervals_and_uncertainty(self):
        def event(i, **metadata):
            return dict(note(i), kind='calendar', metadata=metadata)
        self.c.ingest(k.new_batch(self.c,'cal',[
            event(1,start='2026-01-01T09:00:00+10:00',end='2026-01-01T10:00:00+10:00'),
            event(2,start='2026-01-01T09:30:00+10:00',end='2026-01-01T11:00:00+10:00'),
            event(3,all_day=True,start='2026-01-01',end='2026-01-02'),
            event(4,event_type='seriesMaster'),
            event(5,start='2026-01-01T10:00:00',end='2026-01-01T11:00:00'),
            event(6,cancelled=True),event(7,availability='free')],WHEN))
        def window():
            return self.c.calendar_window('2026-01-01T08:00:00+10:00','2026-01-01T13:00:00+10:00',15)
        before = window()
        self.assertEqual(before['busy_intervals'],[['2025-12-31T23:00:00+00:00','2026-01-01T01:00:00+00:00']])
        self.assertEqual(before['blocked_intervals'],[['2025-12-31T22:45:00+00:00','2026-01-01T01:15:00+00:00']])
        self.assertEqual(before['busy_seconds'],7200)
        self.assertEqual(before['free_candidate_seconds'],9000)
        self.assertEqual(before['coverage'],{'calendar_records':7,'ignored_free_or_cancelled':2,
                                               'unknown_events':3,'intersecting_blocked_events':2})
        self.assertFalse(before['availability_confirmed'])
        unknown = {row['uri']:row for row in before['unknown_events']}
        self.assertEqual({uri:row['reason'] for uri,row in unknown.items()},
                         {'urn:test:3':'all_day_unexpanded','urn:test:4':'recurrence_unexpanded',
                          'urn:test:5':'missing_or_invalid_interval'})
        self.assertEqual(set(before['unknown_event_ids']),{row['id'] for row in unknown.values()})
        for row in before['evidence']+before['unknown_events']:
            self.assertEqual(row['revision'],self.c.active(metadata_only=True)[row['id']]['revision'])
        self.assertEqual(before['snapshot_sha256'],window()['snapshot_sha256'])
        target=unknown['urn:test:3']
        self.c.withdraw(target['id'],target['revision'],WHEN)
        after=window()
        self.assertNotEqual(before['snapshot_sha256'],after['snapshot_sha256'])
        self.assertNotIn(target['id'],after['unknown_event_ids'])
        self.assertEqual(after['coverage']['calendar_records'],6)
        self.assertFalse(after['availability_confirmed'])
        self.c.ingest(k.new_batch(self.c,'cal',[
            event(1,start='2026-01-01T09:00:00+10:00',end='2026-01-01T09:15:00+10:00')],WHEN))
        revised=window()
        self.assertNotEqual(after['snapshot_sha256'],revised['snapshot_sha256'])
        self.assertNotEqual(after['busy_intervals'],revised['busy_intervals'])
        self.assertEqual(revised['busy_seconds'],6300)

    def test_empty_calendar_never_confirms_availability(self):
        report=self.c.calendar_window('2026-01-01T00:00:00Z','2026-01-01T01:00:00Z')
        self.assertEqual(report['coverage']['calendar_records'],0)
        self.assertEqual(report['free_candidate_seconds'],3600)
        self.assertEqual(report['busy_intervals'],[])
        self.assertEqual(report['unknown_events'],[])
        self.assertFalse(report['availability_confirmed'])
        self.assertEqual(report['snapshot_sha256'],k.digest([]))

if __name__=='__main__': unittest.main()
