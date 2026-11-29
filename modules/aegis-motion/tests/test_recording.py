"""Known-answer recording, conformance and provider-boundary cases."""
from contextlib import closing
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import motion


def fixture():
    return json.loads((ROOT / 'fixtures/synthetic.json').read_text())


class Recording(unittest.TestCase):
    def test_revision_history_replay_conflict_and_snapshot_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            full = fixture()
            initial = {**full, 'events': full['events'][:1], 'corrections': [],
                       'snapshot_at': full['events'][0]['at']}
            # Extend a recording; then revise a prior observation with a reviewed correction.
            complete = {**full, 'snapshot_at': full['events'][-1]['at']}
            def call(*args, expected=0):
                p = subprocess.run([sys.executable, '-I', '-B', str(ROOT/'motion.py'), *args,
                                    '--data-root', tmp], capture_output=True, text=True)
                self.assertEqual(p.returncode, expected, p.stderr+p.stdout)
                return json.loads(p.stdout if expected == 0 else p.stderr)
            source = root/'source.json'
            source.write_text(json.dumps(initial))
            r1 = call('record', str(source), '--session', 'study', '--expect-revision', 'none')
            self.assertTrue(call('record', str(source), '--session', 'study', '--expect-revision', 'none')['replayed'])
            r = call('analyse-session', 'study', '--expect-revision', r1['revision'], '--run-id', 'first')
            rep = json.loads((Path(r['directory'])/'report.json').read_text())
            self.assertEqual(rep['tasks'][0]['status'], 'right_censored')
            source.write_text(json.dumps(complete))
            r2 = call('record', str(source), '--session', 'study', '--expect-revision', r1['revision'])
            self.assertNotEqual(r1['revision'], r2['revision'])
            self.assertTrue(call('record', str(source), '--session', 'study', '--expect-revision', r2['revision'])['replayed'])
            source.write_text(json.dumps({**complete,'corrections':[]}))
            call('record', str(source), '--session', 'study', '--expect-revision', r2['revision'], expected=2)
            modified = copy.deepcopy(complete); modified['events'][0]['label'] = 'unaudited rewrite'
            source.write_text(json.dumps(modified))
            call('record', str(source), '--session', 'study', '--expect-revision', r2['revision'], expected=2)
            modified = copy.deepcopy(complete); modified['corrections'].append({'event_id':'w1','reviewer':'alice','reason':'reviewed wait endpoint','replacement':{**complete['events'][3],'until':'2026-11-28T09:09:30Z'}})
            source.write_text(json.dumps(modified))
            call('record', str(source), '--session', 'study', '--expect-revision', r1['revision'], expected=2)
            r3 = call('record', str(source), '--session', 'study', '--expect-revision', r2['revision'])
            self.assertNotEqual(r3['revision'], r2['revision'])
            for version, seconds in ((r2['revision'], 120), (r3['revision'], 90)):
                r=call('analyse-session', 'study', '--expect-revision', version, '--run-id', version[:12])
                rep=json.loads((Path(r['directory'])/'report.json').read_text())
                self.assertEqual(rep['recording']['revision'], version)
                self.assertEqual(rep['tasks'][0]['waiting_seconds'], seconds)
            health=call('health-session','study')
            self.assertEqual((health['ok'],health['revisions'],health['head']), (True,3,r3['revision']))
            with closing(sqlite3.connect(root/'motion-sessions'/'study.sqlite3')) as db, db:
                self.assertEqual(db.execute('select count(*) from revisions').fetchone()[0],3)
                db.execute("update revisions set document='{}' where revision=?",(r2['revision'],))
            call('health-session','study',expected=2)
            call('analyse-session','study','--expect-revision',r2['revision'],'--run-id','corrupt',expected=2)
            self.assertFalse((root/'motion'/'corrupt').exists())

    def test_procedure_and_object_links_are_not_task_completion(self):
        doc = fixture(); e = doc['events'][0]
        step = {**e, 'id':'step-1','kind':'step','label':'Select reviewed request',
                'objects':[{'type':'request','id':'r1','qualifier':'input'},
                           {'type':'document','id':'d1','qualifier':'reference'}]}
        doc['events'].insert(1,step)
        doc['events'][-1]['objects']=[{'type':'request','id':'r1','qualifier':'output'}]
        events,_=motion.prepare(doc); report=motion.analyse(events)
        self.assertEqual(report['variants'], [{'activities':['Review request','File result'],'cases':1}])
        self.assertEqual(report['steps'][0]['id'],'step-1')
        self.assertEqual(report['tasks'][0]['elapsed_seconds'],1200)
        ocel,xes=motion.exports(events)
        row=next(e for e in ocel['events'] if e['id']=='step-1')
        self.assertIn({'objectId':'request:r1','qualifier':'input'},row['relationships'])
        self.assertEqual(sum(o['id']=='request:r1' for o in ocel['objects']),1)
        self.assertTrue(any(x.attrib.get('key')=='aegis:objects' for x in ET.fromstring(xes).iter('string')))
        bad=copy.deepcopy(doc); bad['events'][1]['objects'][0]['type']='task'
        with self.assertRaises(ValueError): motion.prepare(bad)
        bad=copy.deepcopy(doc); bad['events'][1]['actor']='other'
        with self.assertRaises(ValueError): motion.analyse(motion.prepare(bad)[0])

    def test_reference_requires_explicit_cases_and_retains_censoring(self):
        doc=fixture(); case=doc['events'][0]['case']; events,_=motion.prepare(doc)
        reference={'schema_version':'aegis-motion-reference/1','cases':[case,'unobserved'],
                   'activities':['Review request','File result']}
        result=motion.reference_check(events,motion.analyse(events),reference)
        self.assertEqual(result['matched'],1); self.assertEqual(result['not_assessable'],1)
        self.assertEqual(result['directly_follows'],[{'from':'Review request','to':'File result','count':1}])
        self.assertEqual(result['waiting_by_activity'][0]['waiting_seconds'],120)
        self.assertFalse(result['causal_proof'])
        self.assertEqual(result['variant_observations'][0]['cases'], 1)
        self.assertEqual(result['variant_observations'][0]['task_waiting_seconds'],120)
        reference['activities']=['File result']
        result=motion.reference_check(events,motion.analyse(events),reference)
        self.assertEqual(result['deviated'],1)
        self.assertEqual(result['cases'][0]['first_difference'],0)
        doc['events'].pop(); doc['snapshot_at']='2026-11-28T09:23:00Z'; events,_=motion.prepare(doc)
        result=motion.reference_check(events,motion.analyse(events,doc['snapshot_at']),reference)
        self.assertEqual(result['not_assessable'],2); self.assertEqual(result['deviated'],0)

    def test_activitywatch_read_only_selected_window_and_minimisation(self):
        calls=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                calls.append(self.path); path=urlsplit(self.path)
                if path.path=='/api/0/buckets/demo': result={'id':'demo','type':'afkstatus'}
                elif path.path=='/api/0/buckets/demo/events':
                    query=parse_qs(path.query)
                    if query.get('limit') != ['10001']: self.send_error(400); return
                    result=[{'id':7,'timestamp':'2026-11-28T09:00:00Z','duration':20,
                             'data':{'status':'not-afk','title':'PRIVATE SENTINEL'}}]
                else: self.send_error(404); return
                raw=json.dumps(result).encode(); self.send_response(200); self.end_headers(); self.wfile.write(raw)
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                selection={'buckets':['demo'],'start':'2026-11-28T09:00:05Z','end':'2026-11-28T09:00:15Z'}
                doc=motion.collect_activitywatch(selection,'alice','synthetic',server.server_port)
                self.assertEqual(len(calls),2)
                self.assertEqual(doc['events'][0]['at'],selection['start'])
                self.assertEqual(doc['events'][0]['until'],selection['end'])
                self.assertNotIn('PRIVATE SENTINEL',json.dumps(doc))
                self.assertEqual(motion.prepare(doc)[0][0]['state'],'active')
                with self.assertRaises(ValueError): motion.collect_activitywatch({**selection,'buckets':['../secret']},'alice','synthetic',server.server_port)
            finally: server.shutdown();thread.join()

if __name__=='__main__': unittest.main()
