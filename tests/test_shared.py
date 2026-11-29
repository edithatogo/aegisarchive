"""Local synthetic acceptance for shared workbench functions."""
import hashlib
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
spec = importlib.util.spec_from_file_location('workbench_shared_test', ROOT/'workbench.py')
w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
WHEN = '2026-01-01T00:00:00Z'

class Shared(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name); self.data = self.base/'data'

    def call(self,*args, expected=0):
        p=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(self.data),*map(str,args)],capture_output=True,text=True,timeout=60)
        self.assertEqual(p.returncode,expected,p.stderr+p.stdout)
        return json.loads(p.stdout) if expected==0 else p.stderr+p.stdout

    def put(self, scope, records, removed=()):
        # Existing tranche owner validates and persists the synthetic input.
        batch={'schema_version':1,'source':'synthetic','observed_at':WHEN,'cursor_before':None,'cursor_after':None,'records':records,'tombstones':list(removed)}
        batch['batch_id']=hashlib.sha256(json.dumps(batch,sort_keys=True).encode()).hexdigest()
        path=self.base/'batch.json';path.write_text(json.dumps(batch))
        self.call('run','knowledge','--','--collection',scope,'import-batch',path)

    def item(self,id,kind,title,text='evidence',**extra):
        return {'id':id,'kind':kind,'uri':'urn:test:'+id,'title':title,'text':text,**extra}

    def test_inventory_and_refusal_before_native_execution(self):
        result=self.call('models')
        self.assertTrue(result['locked_models']);self.assertEqual(result['native_inference'],'not_run')
        bundle=self.base/'bundle';bundle.mkdir();(bundle/'manifest.json').write_text('{}')
        self.assertIn('model_manifest_digest_mismatch',self.call('models','--bundle',bundle,'--expect-manifest','0'*64,expected=2))
        # A synthetic, non-executed bundle exercises the actual Archive verifier.
        for name in ('app','data','runtime','licenses'):(bundle/name).mkdir()
        asset=bundle/'runtime'/'bge';asset.mkdir();(asset/'model.gguf').write_bytes(b'fixture-not-a-real-model');(asset/'LICENSE').write_text('fixture')
        manifest=bundle/'manifest.json';pkg=w.archive_import('packaging')
        manifest.write_text(json.dumps({'schema_version':1,'files':pkg.files(bundle),'assets':[{'id':'bge','entrypoint':'model.gguf','license_file':'LICENSE'}]}))
        digest=w.sha256(manifest)
        result=self.call('models','--bundle',bundle,'--expect-manifest',digest)
        self.assertEqual(result['available_asset_ids'],['bge']);self.assertEqual(result['native_inference'],'not_run')
        (asset/'model.gguf').write_bytes(b'changed')
        self.assertIn('package integrity mismatch',self.call('models','--bundle',bundle,'--expect-manifest',digest,expected=2))

    def test_graph_scope_review_and_withdrawal(self):
        self.put('one',[self.item('doc','file','Water report',edges=[{'source':'urn:test:doc','relation':'references','target':'urn:test:mail'}]),self.item('mail','email','Email')])
        self.put('two',[self.item('meeting','calendar','Meeting')]);self.put('private',[self.item('secret','note','DO NOT INCLUDE')])
        graph=self.call('graph','--collection','one','--collection','two')
        self.assertNotIn('DO NOT INCLUDE',json.dumps(graph));self.assertEqual(len(graph['nodes']),3)
        self.assertEqual(len(graph['links']),1)
        by_kind={n['type']:n for n in graph['nodes']}
        def endpoint(kind):return {k:by_kind[kind][k] for k in ('id','revision')}
        linkfile=self.base/'links.json';linkfile.write_text(json.dumps({'schema_version':1,'links':[{'source':endpoint('document'),'target':endpoint('meeting'),'relation':'discussed_at','evidence':endpoint('correspondence')}]}))
        sha=w.sha256(linkfile)
        linked=self.call('graph','--collection','one','--collection','two','--links',linkfile,'--expect-links',sha)
        self.assertEqual(len(linked['links']),2)
        ld=self.call('graph','--collection','one','--collection','two','--links',linkfile,'--expect-links',sha,'--jsonld')
        self.assertEqual(ld['@context']['prov'],'http://www.w3.org/ns/prov#')
        self.assertTrue(any('prov:wasDerivedFrom' in node for node in ld['@graph']))
        self.put('two',[],['meeting'])
        self.assertIn('reviewed_link_endpoint_not_current',self.call('graph','--collection','one','--collection','two','--links',linkfile,'--expect-links',sha,expected=2))

    def test_relevance_and_dashboard(self):
        self.put('one',[self.item('doc','file','Water report','aquifer water'),self.item('mail','email','Forest email','trees')])
        cases=self.base/'cases.json';cases.write_text(json.dumps({'schema_version':1,'cases':[{'query':'aquifer','expected_uris':['urn:test:doc']},{'query':'trees','expected_uris':['urn:test:mail']}]}))
        report=self.call('benchmark','--collection','one','--cases',cases,'--limit','1')
        self.assertEqual(report['recall_at_k'],1);self.assertEqual(report['mrr_at_k'],1)
        self.assertNotIn('aquifer',json.dumps(report))
        base=self.base/'baseline.json';base.write_text(json.dumps(report))
        other=self.base/'candidate.json';other.write_text(json.dumps(report))
        compared=self.call('benchmark-compare',base,other)
        self.assertTrue(compared['no_relevance_regression']);self.assertFalse(compared['automatic_promotion'])
        other.write_text(json.dumps({**report,'corpus_sha256':'0'*64}))
        self.assertIn('benchmark_comparison_scope_changed',self.call('benchmark-compare',base,other,expected=2))
        html=self.base/'dashboard.html';self.call('dashboard','--output',html,'--collection','one')
        content=html.read_text();self.assertIn('AegisWorkbench',content)
        for name in ('Archive','Knowledge','Motion','Forge'):self.assertIn(name,content)
        self.assertNotIn('aquifer',content)
        self.call('dashboard','--output',html,expected=2)

    def test_reviewed_intervention_and_repository_graph(self):
        from datetime import datetime, timedelta, timezone
        workspace=self.base/'repo';workspace.mkdir()
        subprocess.run(['git','-C',str(workspace),'init','-q'],check=True)
        (workspace/'input.txt').write_text('synthetic input')
        subprocess.run(['git','-C',str(workspace),'add','input.txt'],check=True)
        subprocess.run(['git','-C',str(workspace),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture'],check=True)
        indexed=self.call('index-repository','--collection','evidence','--workspace',workspace,'--observed-at',WHEN)
        self.assertEqual(indexed['records'],1)
        planfile=self.base/'plan.json'
        plan=self.call('run','forge','--','plan','--workspace',workspace,'--input','input.txt','--output',planfile,'--',sys.executable,'-c','pass')
        def motion(name,begin,seconds):
            at=lambda moment:moment.isoformat(timespec='microseconds').replace('+00:00','Z')
            common={'actor':'test','case':name,'task':name,'label':'Review request','source':'manual'}
            doc={'schema_version':'aegis-motion/1','events':[{**common,'id':name+'-start','at':at(begin),'kind':'task_start'},
                {**common,'id':name+'-active','at':at(begin),'until':at(begin+timedelta(seconds=seconds)),'kind':'observation','state':'active'},
                {**common,'id':name+'-end','at':at(begin+timedelta(seconds=seconds)),'kind':'task_complete'}]}
            source=self.base/(name+'.json');source.write_text(json.dumps(doc))
            receipt=self.call('run','motion','--','analyse',source,'--run-id',name)
            path=self.base/(name+'-receipt.json');path.write_text(json.dumps(receipt));return path
        before=motion('before',datetime.now(timezone.utc)-timedelta(minutes=2),30)
        proposal=self.call('intervention-propose','--before-receipt',before,'--task','before','--plan',planfile,'--min-reduction-seconds','5')
        self.assertFalse(proposal['execution_authorized']);pfile=self.base/'proposal.json';pfile.write_text(json.dumps(proposal))
        self.call('run','forge','--','run',planfile,'--execute','--expect-plan',plan['plan_id'])
        after=motion('after',datetime.now(timezone.utc)+timedelta(seconds=1),20)
        result=self.call('intervention-evaluate','--proposal',pfile,'--expect-proposal',proposal['proposal_id'],'--after-receipt',after,'--after-task','after')
        self.assertEqual(result['elapsed_reduction_seconds'],10);self.assertTrue(result['timing_criterion_met']);self.assertFalse(result['causal_claim'])
        self.call('index-evidence','--collection','evidence','--observed-at',WHEN,'--motion-receipt',before)
        self.call('index-evidence','--collection','evidence','--observed-at',WHEN,'--forge-plan-id',plan['plan_id'])
        types={node['type'] for node in self.call('graph','--collection','evidence')['nodes']}
        self.assertTrue({'repository','task','process_instance','execution_receipt'}<=types)
        self.assertIn('proposal_digest_mismatch',self.call('intervention-evaluate','--proposal',pfile,'--expect-proposal','0'*64,'--after-receipt',after,'--after-task','after',expected=2))

    def test_model_batch_reuses_one_session(self):
        self.put('one',[self.item('a','note','One','water')]);self.put('two',[self.item('b','note','Two','trees')])
        # Test double exercises integration, not the actual native model.
        class Encoder:
            def __enter__(self): return self
            def __exit__(self,*_):pass
            def encode(self,text,query=False):return [1,0] if 'water' in text else [0,1]
        with patch.object(w,'verified_model_bundle',return_value=(self.base/'manifest.json','a'*64)),patch.object(w,'open_embedder',return_value=Encoder()) as opened:
            result=w.model_embed(self.data,['one','two'],self.base,'b'*64)
            self.assertEqual([v['embedded'] for v in result['collections']],[1,1]);opened.assert_called_once()
            result=w.model_search(self.data,'water',['one','two'],self.base,'b'*64,5)
            self.assertEqual(len(result['scopes']),2)

if __name__=='__main__':unittest.main()
