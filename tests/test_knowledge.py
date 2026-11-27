import copy
from email.message import EmailMessage
import importlib.util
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
knowledge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(knowledge)
ARCHIVE = ROOT.parent / 'aegisarchive'
WHEN = '2026-01-01T00:00:00Z'


class Acceptance(unittest.TestCase):
    def test_email_bodies_reuse_extraction_prefer_plain_and_refuse_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            html = EmailMessage()
            html['Subject'] = 'HTML-only message'
            html.set_content('<p>htmlsentinel</p>', subtype='html')
            html_path = root / 'html.eml'; html_path.write_bytes(html.as_bytes())
            alternative = EmailMessage()
            alternative['Subject'] = 'Multipart message'
            alternative.set_content('plainsentinel')
            alternative.add_alternative('<p>alternativesentinel</p>', subtype='html')
            alternative_path = root / 'alternative.eml'; alternative_path.write_bytes(alternative.as_bytes())
            command = [sys.executable, '-I', '-B', str(ROOT / 'knowledge.py'),
                       '--data-root', str(root / 'data'), '--archive-root', str(ARCHIVE),
                       'import-eml', '--source', 'synthetic-mail', '--observed-at', WHEN]
            imported = subprocess.run(command + [str(html_path), str(alternative_path)],
                                      capture_output=True, text=True, timeout=10)
            self.assertEqual(imported.returncode, 0, imported.stderr)
            collection = knowledge.Collection(root / 'data', 'default', ARCHIVE)
            try:
                self.assertEqual(len(collection.search('htmlsentinel')['hits']), 1)
                self.assertEqual(len(collection.search('plainsentinel')['hits']), 1)
                self.assertEqual(collection.search('alternativesentinel')['hits'], [])
                before = collection.active()
                malformed = EmailMessage()
                malformed.set_content('<![unknown]>malformedsentinel', subtype='html')
                malformed_path = root / 'malformed.eml'; malformed_path.write_bytes(malformed.as_bytes())
                rejected = subprocess.run(command + [str(malformed_path)],
                                          capture_output=True, text=True, timeout=10)
                self.assertEqual(rejected.returncode, 2, rejected.stderr)
                self.assertIn('body_extraction_failed', rejected.stderr)
                self.assertEqual(collection.active(), before)
            finally: collection.close()

    def test_graph_extraction_failure_preserves_records_and_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            collection = knowledge.Collection(directory, 'test', ARCHIVE)
            try:
                envelope = {'kind': 'email', 'source': 'graph:mail:account:folder',
                            'id_type': 'ImmutableId', 'observed_at': WHEN, 'cursor_before': None,
                            'page': {'value': [{'id': 'm1', 'subject': 'Existing message',
                                              'body': {'contentType': 'html', 'content': '<p>retainedbody</p>'}}],
                                     '@odata.deltaLink': 'https://graph.microsoft.com/v1.0/me/messages/delta?token=1'}}
                knowledge.graph_page(collection, envelope)
                before = collection.active()
                cursor = collection.cursor(envelope['source'])
                envelope['cursor_before'] = cursor
                envelope['page']['@odata.deltaLink'] = 'https://graph.microsoft.com/v1.0/me/messages/delta?token=2'
                envelope['page']['value'][0]['body']['content'] = '<![unknown]>malformedsentinel'
                envelope['page']['value'].insert(0, {'id': 'm2', 'subject': 'Must not partially import'})
                with self.assertRaisesRegex(ValueError, 'body_extraction_failed'):
                    knowledge.graph_page(collection, envelope)
                self.assertEqual(collection.active(), before)
                self.assertEqual(collection.cursor(envelope['source']), cursor)
                self.assertEqual(collection.db.execute('SELECT count(*) FROM batches').fetchone()[0], 1)
            finally: collection.close()

    def test_scan_refuses_data_root_and_descendants_but_skips_them_from_above(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'selected.txt').write_text('selectedsentinel')
            collection = knowledge.Collection(root / 'data', 'test', ARCHIVE)
            try:
                (collection.directory / 'private.txt').write_text('privatesentinel')
                result = knowledge.scan(collection, root, WHEN)
                self.assertTrue(result['complete'])
                self.assertEqual(result['records'], 1)
                self.assertEqual(collection.search('privatesentinel')['hits'], [])
                before = collection.active()
                for selected in (collection.root, collection.directory):
                    with self.subTest(root=str(selected)):
                        with self.assertRaisesRegex(ValueError, 'scan_root_inside_data_root'):
                            knowledge.scan(collection, selected, WHEN)
                        self.assertEqual(collection.active(), before)
            finally: collection.close()

    def test_transactional_tranches_citations_graph_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as directory:
            collection = knowledge.Collection(directory, 'synthetic', ARCHIVE)
            try:
                records = [{'id': str(index), 'kind': 'note', 'uri': 'urn:test:' + str(index),
                            'title': title, 'text': body, 'edges': [
                                {'source': 'record:' + str(index), 'relation': 'project', 'target': 'shared-project'}]}
                           for index, title, body in [(1, 'alpha', 'alpha provenance'), (2, 'beta', 'other material')]]
                batch = knowledge.new_batch(collection, 'test', records, WHEN, after='first')
                receipt = collection.ingest(batch)
                self.assertEqual(receipt['records'], 2)
                self.assertTrue(collection.ingest(batch)['replayed'])
                result = collection.search('alpha')
                self.assertEqual({item['uri'] for item in result['hits']}, {'urn:test:1', 'urn:test:2'})
                self.assertTrue(all(item['revision'] for item in result['hits']))
                changed = copy.deepcopy(batch); changed['records'][0]['text'] = 'different'
                with self.assertRaisesRegex(ValueError, 'batch_id_reused'):
                    collection.ingest(changed)
                wrong = knowledge.new_batch(collection, 'test', [records[0]], WHEN, after='second')
                wrong['cursor_before'] = 'outdated'
                with self.assertRaisesRegex(ValueError, 'checkpoint_conflict'):
                    collection.ingest(wrong)
                self.assertEqual(collection.cursor('test'), 'first')
                invalid = knowledge.new_batch(collection, 'test', [records[0], {'id': 'broken'}], WHEN, after='second')
                with self.assertRaises(ValueError): collection.ingest(invalid)
                self.assertEqual(collection.cursor('test'), 'first')
                removal = knowledge.new_batch(collection, 'test', [], WHEN, after='third', removed=['1'])
                collection.ingest(removal)
                self.assertEqual(collection.search('alpha')['hits'], [])
                self.assertEqual(collection.health()['active_records'], 1)
                self.assertEqual(collection.db.execute('SELECT count(*) FROM versions').fetchone()[0], 2)
                separate = knowledge.Collection(directory, 'other', ARCHIVE)
                self.assertEqual(separate.search('beta')['hits'], [])
                separate.close()
            finally: collection.close()

    def test_real_scan_resume_deduplication_and_read_only_proposals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'source'; source.mkdir()
            (source / 'a.txt').write_text('same evidence')
            (source / 'b.txt').write_text('same evidence')
            (source / 'c.txt').write_text('third evidence')
            outside = root / 'outside.txt'; outside.write_text('private sentinel')
            (source / 'escape.txt').symlink_to(outside)
            collection = knowledge.Collection(root / 'data', 'test', ARCHIVE)
            try:
                first = knowledge.scan(collection, source, WHEN, limit=2)
                self.assertTrue(first['has_more'])
                second = knowledge.scan(collection, source, WHEN, limit=2, after=first['resume_after'])
                self.assertFalse(second['complete'])
                self.assertEqual(len(second['errors']), 1)
                self.assertEqual(collection.search('sentinel')['hits'], [])
                proposals = collection.proposals()
                self.assertEqual(proposals['applied'], 0)
                self.assertTrue(any(p['kind'] == 'duplicate_review' for p in proposals['proposals']))
                self.assertTrue((source / 'a.txt').exists() and (source / 'b.txt').exists())
                (source / 'c.txt').unlink()
                knowledge.scan(collection, source, WHEN, limit=1)
                self.assertTrue(collection.search('third')['hits'])  # Partial rescan never infers deletion.
            finally: collection.close()

    def test_graph_calendar_delta_and_mail_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            collection = knowledge.Collection(directory, 'test', ARCHIVE)
            try:
                envelope = {'kind': 'calendar', 'source': 'graph:calendar:account:window',
                            'id_type': 'ImmutableId', 'observed_at': WHEN, 'cursor_before': None,
                            'page': {'value': [
                                {'id': 'event-' + str(index), 'subject': 'Synthetic meeting',
                                 'start': {'dateTime': start, 'timeZone': 'UTC'},
                                 'end': {'dateTime': end, 'timeZone': 'UTC'}}
                                for index, start, end in [
                                    (1, '2026-01-02T09:00:00', '2026-01-02T10:00:00'),
                                    (2, '2026-01-02T09:30:00', '2026-01-02T10:30:00')]],
                                     '@odata.deltaLink': 'https://graph.microsoft.com/v1.0/me/calendarView/delta?token=synthetic'}}
                receipt = knowledge.graph_page(collection, envelope)
                self.assertNotIn('token=synthetic', json.dumps(receipt))
                self.assertEqual(len(collection.proposals()['proposals']), 1)
                envelope['cursor_before'] = envelope['page']['@odata.deltaLink']
                envelope['page'] = {'value': [{'id': 'event-2', '@removed': {'reason': 'deleted'}}],
                                    '@odata.deltaLink': 'https://graph.microsoft.com/v1.0/me/calendarView/delta?token=second'}
                knowledge.graph_page(collection, envelope)
                self.assertEqual(collection.proposals()['proposals'], [])
                records = [{'id': str(index), 'kind': 'email', 'uri': 'urn:mail:' + str(index),
                            'title': 'Synthetic mail', 'text': '', 'metadata': {'sender': 'example@example.invalid'}}
                           for index in range(3)]
                collection.ingest(knowledge.new_batch(collection, 'mail', records, WHEN))
                self.assertEqual(collection.proposals()['proposals'][0]['kind'], 'mail_rule')
                envelope['page']['@odata.deltaLink'] = 'https://untrusted.invalid/delta'
                with self.assertRaisesRegex(ValueError, 'checkpoint_origin'):
                    knowledge.graph_page(collection, envelope)
            finally: collection.close()

    def test_sparse_delta_keeps_fields_and_repeated_versions_stop_safely(self):
        with tempfile.TemporaryDirectory() as directory:
            collection = knowledge.Collection(directory, 'test', ARCHIVE)
            try:
                envelope = {'kind': 'email', 'source': 'graph:mail:scope', 'id_type': 'ImmutableId',
                            'observed_at': WHEN, 'cursor_before': None, 'page': {'value': [
                                {'id': 'm1', 'subject': 'Before', 'body': {'contentType': 'text', 'content': 'retained body'},
                                 'from': {'emailAddress': {'address': 'example@example.invalid'}},
                                 'webLink': 'https://example.invalid/message', 'conversationId': 'thread'}],
                            '@odata.deltaLink': 'https://graph.microsoft.com/v1.0/me/messages/delta?token=1'}}
                knowledge.graph_page(collection, envelope)
                envelope['cursor_before'] = envelope['page']['@odata.deltaLink']
                envelope['page'] = {'value': [{'id': 'm1', 'subject': 'After'}],
                                    '@odata.deltaLink': 'https://graph.microsoft.com/v1.0/me/messages/delta?token=2'}
                knowledge.graph_page(collection, envelope)
                record = next(iter(collection.active().values()))
                self.assertEqual(record['title'], 'After')
                self.assertEqual(record['text'], 'retained body')
                self.assertEqual(record['uri'], 'https://example.invalid/message')
                self.assertEqual(record['metadata']['sender'], 'example@example.invalid')
                self.assertEqual(len(record['edges']), 1)
                self.assertTrue(knowledge.graph_page(collection, envelope)['replayed'])
                envelope['page']['value'].append({'id': 'm1', 'subject': 'Ambiguous version'})
                with self.assertRaisesRegex(ValueError, 'explicit_reconciliation'):
                    knowledge.graph_page(collection, envelope)
                self.assertEqual(collection.cursor(envelope['source']), 'https://graph.microsoft.com/v1.0/me/messages/delta?token=2')
            finally: collection.close()

    def test_scan_checkpoint_survives_output_loss_and_enumeration_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'source'; source.mkdir()
            (source / 'a.txt').write_text('alpha')
            (source / 'b.txt').write_text('beta')
            collection = knowledge.Collection(root / 'data', 'test', ARCHIVE)
            try:
                knowledge.scan(collection, source, WHEN, limit=1)
                saved = collection.cursor('files:' + source.as_uri())
                self.assertEqual(json.loads(saved)['after'], 'a.txt')
                def failed_walk(*args, **kwargs):
                    kwargs['onerror'](PermissionError('synthetic enumeration failure'))
                    return iter(())
                with patch.object(knowledge.os, 'walk', failed_walk):
                    with self.assertRaisesRegex(ValueError, 'checkpoint_unchanged'):
                        knowledge.scan(collection, source, WHEN, limit=1)
                self.assertEqual(collection.cursor('files:' + source.as_uri()), saved)
                result = knowledge.scan(collection, source, WHEN, limit=1)
                self.assertTrue(result['complete'])
                self.assertEqual(result['resume_after'], 'b.txt')
                self.assertEqual(len(collection.active()), 2)
            finally: collection.close()

    def test_metadata_types_and_proposal_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            collection = knowledge.Collection(directory, 'test', ARCHIVE)
            try:
                bad = {'id': 'bad', 'kind': 'email', 'uri': 'urn:test:bad', 'title': '', 'text': '',
                       'metadata': {'sender': {'unexpected': 'object'}}}
                with self.assertRaisesRegex(ValueError, 'typed_metadata'):
                    collection.ingest(knowledge.new_batch(collection, 'test', [bad], WHEN))
                events = [{'id': str(index), 'kind': 'calendar', 'uri': 'urn:test:' + str(index),
                           'title': '', 'text': '', 'metadata': {'start': WHEN, 'end': '2026-01-01T01:00:00Z'}}
                          for index in range(30)]
                collection.ingest(knowledge.new_batch(collection, 'test', events, WHEN))
                report = collection.proposals()
                self.assertEqual(len(report['proposals']), 100)
                self.assertTrue(report['truncated'])
            finally: collection.close()

    def test_health_is_read_only_for_valid_empty_and_partial_databases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            valid = knowledge.Collection(root, 'valid', ARCHIVE)
            valid.close()
            for name in ('empty', 'partial'):
                location = root / 'knowledge' / name
                location.mkdir(parents=True)
                database = location / 'state.sqlite3'
                database.touch()
                if name == 'partial':
                    connection = sqlite3.connect(database)
                    connection.execute('CREATE TABLE incomplete(id TEXT)')
                    connection.close()
            for name in ('valid', 'empty', 'partial'):
                database = root / 'knowledge' / name / 'state.sqlite3'
                before = database.read_bytes()
                process = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'knowledge.py'),
                    '--data-root', str(root), '--collection', name, 'health'],
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(process.returncode, 0 if name == 'valid' else 2, process.stderr)
                self.assertEqual(database.read_bytes(), before)
                self.assertEqual(json.loads(process.stdout)['ok'], name == 'valid')


if __name__ == '__main__': unittest.main()
