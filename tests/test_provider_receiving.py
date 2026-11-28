"""Synthetic executable transports; never native qualification."""
import copy
import json
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion

WHEN = '2026-11-28T01:00:00Z'


def mail_fixture(root):
    raw = root / 'source.eml'
    raw.write_bytes(b'From: a@example.invalid\r\nTo: b@example.invalid\r\nSubject: Example\r\n\r\nSynthetic\r\n')
    envelope = root / 'envelope.json'
    metadata = {'schema_version':'1.0.0','source_id':'fixture/copy','source_sha256':motion.digest(raw.read_bytes()),
                'byte_length':raw.stat().st_size,'observed_at':WHEN,'fidelity':'raw_rfc5322',
                'coverage_claim':'unknown','producer':{'name':'synthetic','version':'1'},
                'rights_ref':'synthetic-original','scope_ref':'synthetic-only'}
    envelope.write_text(json.dumps(metadata))
    def identity(namespace,value):
        return hashlib.sha256(('mailweft/v1/'+namespace+'\0'+value).encode()).hexdigest()
    ids = {'source_copy_id':'copy_'+identity('source-copy',metadata['source_id']+'\0'+metadata['source_sha256']),
           'message_candidate_id':'msg_'+identity('message-bytes',metadata['source_sha256']),
           'observation_event_id':'event_'+'3'*64}
    receipt = {**{key:metadata[key] for key in ('schema_version','source_sha256','byte_length','observed_at','fidelity','coverage_claim')},
               **ids,'converter_version':'0.7.0','parser_version':'mail-parser/1.0.1','assurance':'bytes_matched_metadata_caller_asserted',
               **{key:'4'*64 for key in ('metadata_sha256','producer_sha256')},
               'rights_ref_sha256':identity('source-rights-ref',metadata['rights_ref']),
               'scope_ref_sha256':identity('source-scope-ref',metadata['scope_ref'])}
    log = {'objectTypes':[{'name':'source_copy','attributes':[]},{'name':'message','attributes':[]},{'name':'unused','attributes':[]}],
           'eventTypes':[{'name':'observation','attributes':[]}],
           'objects':[{'id':ids['source_copy_id'],'type':'source_copy','attributes':[],'relationships':[]},
                      {'id':ids['message_candidate_id'],'type':'message','attributes':[],'relationships':[]}],
           'events':[{'id':ids['observation_event_id'],'type':'observation','time':WHEN,'attributes':[],
                      'relationships':[{'objectId':ids[k],'qualifier':'evidence'} for k in ('source_copy_id','message_candidate_id')]}]}
    conversion = {'schema_version':'1.3.0','source_sha256':metadata['source_sha256'],
                  'source_copy_id':ids['source_copy_id'],'message_candidate_id':ids['message_candidate_id'],'log':log}
    return raw, envelope, {'conversion':conversion,'receipt':receipt}


def fake(root, payload, stats=False):
    exe = root / 'fake-provider'
    body = ('import sys,json\nassert sys.argv[1:3]==["ocel_type_stats","--ocel"]\n'
            'assert len(sys.argv)==5\nopen(sys.argv[4],"w").write('+repr(json.dumps(payload))+')\n' if stats else
            'import sys\nassert sys.argv[1]=="convert-evidence"\nprint('+repr(json.dumps(payload))+')\n')
    exe.write_text('#!'+sys.executable+'\n'+body); exe.chmod(0o700)
    return str(exe),motion.digest(exe.read_bytes())


@unittest.skipIf(sys.platform=='win32','synthetic POSIX transport only')
class ProviderReceiving(unittest.TestCase):
    def test_receipt_bound_to_bytes_and_event_object_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); raw, envelope, valid=mail_fixture(root)
            self.assertEqual(motion.mailweft(*fake(root,valid),raw,envelope)['result'],valid)
            for key,value in [('source_sha256','0'*64),('byte_length',1),('fidelity','rendered_html'),
                              ('observed_at','2026-11-27T01:00:00Z'),('observation_event_id','event_'+'9'*64)]:
                bad=copy.deepcopy(valid); bad['receipt'][key]=value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    motion.mailweft(*fake(root,bad),raw,envelope)
            for key in ('source_id','scope_ref','rights_ref'):
                metadata=json.loads(envelope.read_text()); changed={**metadata,key:'different-selection'}
                envelope.write_text(json.dumps(changed))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    motion.mailweft(*fake(root,valid),raw,envelope)
                envelope.write_text(json.dumps(metadata))
            raw.write_bytes(raw.read_bytes()+b'changed')
            with self.assertRaises(ValueError): motion.mailweft(*fake(root,valid),raw,envelope)

    def test_rust4pm_checks_exact_type_counts_not_just_exit_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); _,_,valid=mail_fixture(root)
            source=root/'log.json'; source.write_text(json.dumps(valid['conversion']['log']))
            counts={'event_type_counts':{'observation':1},'object_type_counts':{'source_copy':1,'message':1}}
            result=motion.rust4pm_stats(*fake(root,counts,True),source)
            self.assertEqual(result['result'],counts)
            self.assertEqual(result['input_sha256'],motion.digest(source.read_bytes()))
            for bad in ({**counts,'event_type_counts':{'observation':0}}, {**counts,'event_type_counts':{'observation':True}}, {**counts,'object_type_counts':{'source_copy':1,'message':1,'unknown':0}}, []):
                with self.assertRaises(ValueError): motion.rust4pm_stats(*fake(root,bad,True),source)
            source.write_text('{}')
            with self.assertRaises(ValueError): motion.rust4pm_stats(*fake(root,counts,True),source)
