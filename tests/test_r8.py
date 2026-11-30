"""Regression checks for bounded R8 evidence, review and evaluation."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('r8',ROOT/'extensions.py')
r8=importlib.util.module_from_spec(spec);spec.loader.exec_module(r8)
w=r8.w

class R8(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.data=self.root/'data'

    def put(self,name,records,removed=()):
        owner=w.module_owner('knowledge');c=owner.Collection(self.data,name,w.archive_root())
        try:
            batch={'schema_version':1,'source':'fixture','observed_at':'2026-01-01T00:00:00Z','cursor_before':None,'cursor_after':None,'records':records,'tombstones':list(removed)}
            batch['batch_id']=w.canonical_hash(batch);c.ingest(batch)
        finally:c.close()

    def test_grounded_evidence_and_reviewed_links(self):
        a={'id':'a','kind':'file','uri':'urn:fixture:a','title':'Water report','text':'Water use was observed. See urn:fixture:b.'}
        b={'id':'b','kind':'note','uri':'urn:fixture:b','title':'Related note','text':'Unrelated wording, linked evidence.'}
        self.put('one',[a]);self.put('two',[b]);self.put('secret',[{**a,'title':'PRIVATE', 'text':'Water PRIVATE'}])
        g=w.graph(self.data,['one','two']);nodes={n['scope']:{k:n[k] for k in ('id','revision')} for n in g['nodes']}
        links=self.root/'links.json';links.write_text(json.dumps({'schema_version':1,'links':[{'source':nodes['knowledge:one'],'target':nodes['knowledge:two'],'relation':'references','evidence':nodes['knowledge:one']}]}))
        out=r8.grounded(self.data,'water',['one','two'],links=links,expected=w.sha256(links))
        self.assertEqual({e['uri'] for e in out['evidence']},{a['uri'],b['uri']});self.assertNotIn('PRIVATE',json.dumps(out))
        self.assertTrue(all(e['revision'] and e['quote'] for e in out['evidence']))
        self.put('two',[],['b'])
        with self.assertRaises(ValueError):r8.grounded(self.data,'water',['one','two'],links=links,expected=w.sha256(links))

    def test_candidate_never_promoted(self):
        a={'id':'a','kind':'file','uri':'urn:fixture:a','title':'Water report','text':'Water use.'}
        self.put('one',[a]);self.put('two',[a])
        out=r8.grounded(self.data,'water',['one','two'])
        self.assertEqual(len(out['identity_candidates']),1);self.assertFalse(out['identity_candidates'][0]['automatic_merge']);self.assertEqual(out['reviewed_links'],[])

    def test_regression_guard_uses_per_case_rows(self):
        def report(rows):
            return {'schema_version':1,'dataset_sha256':'a'*64,'split_sha256':'b'*64,'task':'classification','provider':'fixture','per_case':[{'id':str(i),'score':score,'seconds':.01} for i,score in enumerate(rows)]}
        a=report([1,0]);b=report([0,1]);out=r8.guard(a,b,max_case_regressions=0)
        self.assertEqual(out['mean_change'],0);self.assertEqual(out['regressed_cases'],1);self.assertEqual(out['decision'],'hold');self.assertFalse(out['automatic_promotion'])
        a['per_case'][0]['recall']=1;b['per_case'][0]['recall']=.5
        self.assertEqual(r8.evaluation_history([a,b])['entries'][0]['decision'],'hold')
        b['split_sha256']='c'*64
        with self.assertRaises(ValueError):r8.guard(a,b)

    def test_review_queue_never_executes(self):
        import sys
        f=w.module_owner('forge');plan=f.make_plan(self.root,[sys.executable,'-c','raise SystemExit(42)'])
        path=self.root/'plan.json';path.write_text(json.dumps(plan));result=r8.review_queue(self.data,[path])
        self.assertEqual(result[0]['steps'][0]['status'],'ready_for_review');self.assertIsNone(f.lookup_receipt(plan['plan_id'],self.data))
        path.write_text(json.dumps({**plan,'argv':[sys.executable,'-c','pass']}))
        with self.assertRaises(ValueError):r8.review_queue(self.data,[path])

    def test_action_catalogue_scope_and_fields(self):
        action=r8.console_actions(self.data,[])
        result=action({'action':'actions'})
        self.assertEqual(result['schema_version'],1)
        self.assertFalse(result['execution_enabled'])
        entries={a['name']:a for a in result['actions']}
        self.assertEqual(set(entries),{'actions','status','search','grounded','graph','session','record','queue',
                                       'archive-search','knowledge-search','proposals','calendar-window','motion-summary'})
        self.assertEqual(entries['record']['fields'],['expected','kind','actor','case','task','label'])
        self.assertEqual(entries['record']['effect'],'manual_observation')
        self.assertFalse(entries['record']['scope_selected'])
        self.assertFalse(entries['search']['scope_selected'])
        self.assertTrue(entries['actions']['scope_selected'])
        for name in set(entries)-{'record'}:
            self.assertEqual(entries[name]['effect'],'read_only')
        for body in ({'action':'actions','extra':True},{'action':'execute'},{'action':'record'}):
            with self.assertRaisesRegex(ValueError,'unsupported_action_or_fields'):
                action(body)
        self.put('selected',[{'id':'a','kind':'note','uri':'urn:fixture:a','title':'Example','text':'Synthetic evidence.'}])
        selected=r8.console_actions(self.data,['selected'],session='study')({'action':'actions'})
        entries={a['name']:a for a in selected['actions']}
        for name in ('search','grounded','graph','session','record','knowledge-search','proposals','calendar-window','motion-summary'):
            self.assertTrue(entries[name]['scope_selected'])
        self.assertFalse(entries['queue']['scope_selected'])
        self.assertFalse(entries['archive-search']['scope_selected'])
        self.assertNotIn(str(self.data),json.dumps(selected))
        from unittest.mock import patch
        with patch.object(w,'verify',return_value={'ok':False}):
            with self.assertRaisesRegex(ValueError,'suite_integrity_failed'):
                action({'action':'actions'})

    def test_module_workflow_scopes_and_cli_http_parity(self):
        import http.client
        import subprocess
        import sys
        import threading

        calendar={'id':'meeting','kind':'calendar','uri':'urn:fixture:meeting','title':'Planning meeting',
                  'text':'Fictional planning meeting','metadata':{'start':'2026-01-01T09:00:00Z',
                  'end':'2026-01-01T10:00:00Z'}}
        self.put('selected',[calendar])
        self.put('unselected',[{**calendar,'title':'UNSELECTED_MARKER','text':'UNSELECTED_MARKER'}])
        archive=self.data/'aegisarchive'
        archive.mkdir(parents=True)
        db=archive/'catalogue.sqlite'
        script="""from portable.document_catalogue import Catalogue
from portable.document_search import SearchIndex
from portable.document_extract import extract
import sys
c=Catalogue(sys.argv[1])
r=c.register('https://example.invalid/source',b'archiveneedle','text/plain',handling='public')
SearchIndex(c).add(extract(b'archiveneedle'),r['source_id'],r['revision_id'])
c.close()
"""
        proc=subprocess.run([sys.executable,'-B','-c',script,str(db)],cwd=ROOT/'modules/aegisarchive',
                            capture_output=True,text=True,timeout=30)
        self.assertEqual(proc.returncode,0,proc.stderr)
        server=r8.make_server(self.data,['selected'],archive_catalogues=[str(db)],session='study')
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host='127.0.0.1:'+str(server.server_port)
        def request(doc):
            connection=http.client.HTTPConnection(host,timeout=30)
            try:
                connection.request('POST','/api',json.dumps(doc),{
                    'Content-Type':'application/json','Origin':'http://'+host,
                    'Authorization':'Bearer '+server.token})
                response=connection.getresponse()
                return response.status,json.loads(response.read())
            finally:connection.close()
        cases=[
            {'action':'archive-search','query':'archiveneedle'},
            {'action':'knowledge-search','query':'planning'},
            {'action':'proposals','collection':'selected'},
            {'action':'calendar-window','collection':'selected','start':'2026-01-01T08:00:00Z',
             'end':'2026-01-01T11:00:00Z','buffer_minutes':15},
            {'action':'motion-summary'},
        ]
        results={}
        for doc in cases:
            status,result=request(doc)
            self.assertEqual(status,200)
            command=[sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(self.data),
                     'console','--collection','selected','--archive-catalogue',str(db),'--session','study',
                     '--request',json.dumps(doc)]
            proc=subprocess.run(command,capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertEqual(result,json.loads(proc.stdout))
            self.assertNotIn('UNSELECTED_MARKER',json.dumps(result))
            results[doc['action']]=result
        self.assertEqual(len(results['archive-search']['scopes']),1)
        self.assertEqual(len(results['archive-search']['scopes'][0]['hits']),1)
        self.assertTrue(results['archive-search']['scopes'][0]['scope'].startswith('archive:'))
        self.assertEqual([s['scope'] for s in results['knowledge-search']['scopes']],['knowledge:selected'])
        self.assertEqual(results['calendar-window']['report']['busy_seconds'],3600)
        self.assertEqual(results['calendar-window']['report']['free_candidate_seconds'],5400)
        self.assertIsNone(results['motion-summary']['report'])
        for name in ('proposals','calendar-window'):
            doc=next(c for c in cases if c['action']==name)
            status,result=request({**doc,'collection':'unselected'})
            self.assertEqual(status,400)
            self.assertEqual(result['detail'],'collection_not_selected')
        self.assertEqual(request({'action':'archive-search','query':'a','archive_catalogue':str(db)})[0],400)
        self.assertEqual(request({'action':'execute'})[0],400)

    def test_interactive_api_scope_and_manual_record(self):
        import http.client
        import subprocess
        import sys
        import threading
        server=r8.make_server(self.data,[],session='manual')
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        host='127.0.0.1:'+str(server.server_port)
        def request(action,body,token=None,origin=None,host_header=None):
            c=http.client.HTTPConnection(host,timeout=5)
            headers={'Content-Type':'application/json','Origin':origin or 'http://'+host,'Authorization':'Bearer '+(token or server.token),'Host':host_header or host}
            try:
                c.request('POST','/api',json.dumps({'action':action,**body}),headers)
                response=c.getresponse();return response.status,json.loads(response.read())
            finally:c.close()
        self.assertEqual(request('status',{},token='wrong')[0],403)
        self.assertEqual(request('actions',{},token='wrong')[0],403)
        self.assertEqual(request('actions',{'extra':True})[0],400)
        self.assertEqual(request('status',{},origin='http://evil.invalid')[0],403)
        self.assertEqual(request('status',{},host_header='evil.invalid')[0],403)
        self.assertNotIn('portal_search', request('status', {})[1])
        self.assertEqual(request('execute',{})[0],400)
        self.assertEqual(request('search',{'query':'secret','collections':['unselected']})[0],400)
        status,head=request('session',{});self.assertEqual(status,200);self.assertEqual(head['revision'],'none')
        event={'expected':'none','kind':'task_start','actor':'test','case':'case1','task':'task1','label':'Review'}
        status,first=request('record',event);self.assertEqual(status,200)
        self.assertEqual(request('record',event)[0],400)
        status,summary=request('motion-summary',{})
        self.assertEqual(status,200)
        self.assertEqual(summary['revision'],first['revision'])
        self.assertFalse(summary['external_effects'])
        self.assertEqual(summary['report']['event_count'],1)
        self.assertEqual(summary['report']['tasks'][0]['status'],'right_censored')
        def terminal(action, fields=None):
            body = json.dumps({'action': action, **(fields or {})})
            return subprocess.run([sys.executable, '-I', '-B', str(ROOT/'workbench.py'),
                                   '--data-root', str(self.data), 'console', '--session',
                                   'manual', '--request', body], capture_output=True, text=True, timeout=30)

        for action in ('status', 'session', 'queue', 'actions', 'motion-summary'):
            result = terminal(action)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), request(action, {})[1])
        self.assertEqual(terminal('record', event).returncode, 2)
        result = terminal('record', {**event, 'kind': 'step', 'expected': first['revision']})
        self.assertEqual(result.returncode, 0, result.stderr)
        second = json.loads(result.stdout)
        self.assertNotEqual(first['revision'],second['revision'])
        session = request('session', {})[1]
        self.assertEqual(session['revision'], second['revision'])
        self.assertEqual(session['document']['events'][-1]['source'], 'manual-cli')
        status, complete = request('record', {**event, 'kind':'task_complete', 'expected':second['revision']})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(terminal('session').stdout)['revision'], complete['revision'])

    def test_live_portal_search_exposes_only_the_selected_destination(self):
        import http.client
        import threading

        url = 'https://portal.example.test/search?type=guide'
        server = r8.make_server(self.data, [], portal_search_url=url, portal_query_param='q')
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        connection = http.client.HTTPConnection(server.host, timeout=5)
        self.addCleanup(connection.close)
        headers = {'Content-Type': 'application/json', 'Origin': 'http://' + server.host,
                   'Authorization': 'Bearer ' + server.token}

        def request(body, credentials=headers):
            connection.request('POST', '/api', json.dumps(body), headers=credentials)
            response = connection.getresponse()
            return response.status, json.loads(response.read())

        status, configuration = request({'action': 'status'})
        self.assertEqual(status, 200)
        self.assertEqual(configuration['portal_search'], {'url': url, 'query_param': 'q'})
        self.assertFalse(configuration['execution_enabled'])
        status, catalogue = request({'action': 'actions'})
        self.assertEqual(status, 200)
        self.assertIn('actions', {entry['name'] for entry in catalogue['actions']})
        self.assertNotIn('portal_search', {entry['name'] for entry in catalogue['actions']})
        self.assertNotIn(url, json.dumps(catalogue))
        status, refused = request({'action': 'status'}, {**headers, 'Authorization': 'Bearer wrong'})
        self.assertEqual(status, 403)
        self.assertNotIn(url, json.dumps(refused))
        self.assertEqual(request({'action': 'status', 'portal_search': 'https://other.example.test'})[0], 400)
        self.assertEqual(request({'action': 'portal_search', 'query': 'guide'})[0], 400)

        connection.request('GET', '/')
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader('Referrer-Policy'), 'no-referrer')
        self.assertIn("form-action 'none'", response.getheader('Content-Security-Policy'))
        self.assertNotIn(url.encode(), response.read())

    def test_live_portal_search_checks_startup_options(self):
        url = 'https://portal.example.test/search'
        userinfo = ":".join(("fixture-user", "fixture-pass"))
        credential_url = f"https://{userinfo}@portal.example.test/search"
        options = (
            (None, 'q', 'portal_search_url_required'),
            (url, '', 'invalid_portal_query_param'),
            ('javascript:alert(1)', None, 'invalid_browser_source_url'),
            (credential_url, None, 'invalid_browser_source_url'),
            (url + '?sig=example', None, 'invalid_browser_source_url'),
        )
        for destination, parameter, error in options:
            with self.subTest(destination=destination, parameter=parameter):
                with self.assertRaisesRegex(ValueError, error):
                    r8.make_server(self.data, [], portal_search_url=destination, portal_query_param=parameter)

    def test_native_oracles_reject_changed_output(self):
        spec=importlib.util.spec_from_file_location('native',ROOT/'scripts/qualify_providers.py')
        native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
        native.oracle('rust4pm',3,3)
        with self.assertRaises(ValueError):native.oracle('rust4pm',2,3)
        native.oracle('dapane',{'totals':{'rounded':'150.00'}})
        with self.assertRaises(ValueError):native.oracle('dapane',{'totals':{'rounded':'250.00'}})
        s={'summary.json':{'scenario_id':'factory_bottleneck_v1','event_count':4,'observed_kind_order':[1,2,4,3],'summary_hash':'1d53b73b244a84de'},'replay-comparison.json':{'status':'matched','comparison_basis':'expected_kind_order','summary_hash':'1d53b73b244a84de'}}
        native.oracle('kairos',s);s['summary.json']['observed_kind_order']=[1,2,3,4]
        with self.assertRaises(ValueError):native.oracle('kairos',s)
        log={'result':{'conversion':{'log':{'events':[{'id':'e','relationships':[{'objectId':'o'}]}],'objects':[{'id':'o'}]}}}}
        native.oracle('mailweft',log,1);log['result']['conversion']['log']['objects']=[]
        with self.assertRaises(ValueError):native.oracle('mailweft',log,1)

if __name__=='__main__':unittest.main()
