"""Shared-model plumbing, using labelled deterministic test doubles, not inference."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('knowledge_shared_test', ROOT / 'knowledge.py')
k = importlib.util.module_from_spec(spec); spec.loader.exec_module(k)
MODEL = 'a' * 64
WHEN = '2026-01-01T00:00:00Z'

class Encoder:
    def __init__(self): self.calls = []
    def encode(self, text, query=False):
        self.calls.append((text, query))
        return [1, 0] if 'water' in text else [0, 1]

class SharedModel(unittest.TestCase):
    def test_incremental_vectors_and_current_scope(self):
        with tempfile.TemporaryDirectory() as data:
            c = k.Collection(data, 'test', ROOT.parent/'aegisarchive')
            try:
                def put(identifier, text):
                    r={'id':identifier,'kind':'note','uri':'urn:test:'+identifier,'title':identifier,'text':text}
                    c.ingest(k.new_batch(c,'fixture',[r],WHEN))
                put('one','water'); put('two','trees')
                encoder=Encoder()
                self.assertEqual(c.embed(encoder=encoder, model=MODEL)['embedded'],2)
                self.assertEqual(c.embed(encoder=encoder, model=MODEL)['embedded'],0)
                self.assertEqual(len(encoder.calls),2)
                self.assertEqual(c.search('water',encoder=encoder,model=MODEL)['hits'][0]['uri'],'urn:test:one')
                put('one','water revised')
                with self.assertRaisesRegex(ValueError,'embedding_index_incomplete'):
                    c.search('water',encoder=encoder,model=MODEL)
                self.assertEqual(c.embed(encoder=encoder,model=MODEL)['embedded'],1)
                self.assertEqual(c.embed(encoder=encoder,model='b'*64)['embedded'],2)
                with self.assertRaisesRegex(ValueError,'embedding_index_incomplete'):
                    c.search('water',encoder=encoder,model=MODEL)
            finally: c.close()

    def test_changed_records_during_embedding_do_not_commit_stale_vectors(self):
        with tempfile.TemporaryDirectory() as data:
            c=k.Collection(data,'test',ROOT.parent/'aegisarchive')
            try:
                r={'id':'one','kind':'note','uri':'urn:test:one','title':'one','text':'water'}
                c.ingest(k.new_batch(c,'fixture',[r],WHEN))
                class Changing(Encoder):
                    def encode(self,text,query=False):
                        c.ingest(k.new_batch(c,'fixture',[{**r,'text':'revised'}],WHEN))
                        return [1,0]
                with self.assertRaisesRegex(ValueError,'records_changed_during_embedding'):
                    c.embed(encoder=Changing(),model=MODEL)
                self.assertEqual(c.db.execute('SELECT count(*) FROM vectors').fetchone()[0],0)
                self.assertEqual(next(iter(c.active().values()))['text'],'revised')
            finally:c.close()

    def test_withdrawal_during_query_does_not_return_stale_hit(self):
        with tempfile.TemporaryDirectory() as data:
            c=k.Collection(data,'test',ROOT.parent/'aegisarchive')
            try:
                r={'id':'one','kind':'note','uri':'urn:test:one','title':'one','text':'water'}
                c.ingest(k.new_batch(c,'fixture',[r],WHEN))
                c.embed(encoder=Encoder(),model=MODEL)
                class Withdrawing(Encoder):
                    def encode(self,text,query=False):
                        c.ingest(k.new_batch(c,'fixture',[],WHEN,removed=['one']))
                        return [1,0]
                with self.assertRaisesRegex(ValueError,'records_changed_during_search'):
                    c.search('water',encoder=Withdrawing(),model=MODEL)
                self.assertFalse(c.active())
            finally:c.close()
