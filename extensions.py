"""Bounded graph context, model regression decisions and selected review queues."""
import importlib.util
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import statistics

ROOT=Path(__file__).resolve().parent
_spec=importlib.util.spec_from_file_location('aegis_workbench',ROOT/'workbench.py')
w=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(w)


def grounded(data,query,collections,limit=10,links=None,expected=None,bundle=None,model_manifest=None):
    """Extractive synthesis only; evidence passages are verbatim, not generated claims."""
    if not isinstance(query,str) or not query.strip() or len(query)>4096 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError('invalid_grounded_query')
    before=w.graph(data,collections,links=links,expected=expected)
    nodes={n['id']:n for n in before['nodes']};records={};seeds=[]
    terms=set(re.findall(r'\w+',query.casefold()))
    if bool(bundle)!=bool(model_manifest):raise ValueError('reviewed_model_bundle_required')
    model_hits={}
    if bundle:
        model_hits={scope['scope']:scope['hits'] for scope in w.model_search(data,query,collections,bundle,model_manifest,limit)['scopes']}
    with w.selected_collections(data,collections) as selected:
        for name,c in selected:
            # Reuse the existing FTS owner and avoid copying an unselected scope.
            for hit in (model_hits['knowledge:'+name] if bundle else c.search(query,limit,graph=False)['hits']):
                key='urn:aegis:knowledge:'+name+':'+hit['id']
                if nodes.get(key,{}).get('revision')!=hit['revision']:raise ValueError('graph_source_changed')
                seeds.append(key)
            for key,row in c.active().items():
                records['urn:aegis:knowledge:'+name+':'+key]=row
    if any(nodes.get(key,{}).get('revision')!=row['revision'] for key,row in records.items()):
        raise ValueError('graph_source_changed')
    chosen=list(dict.fromkeys(seeds));linked=[]
    # One-hop expansion only. All evidence is selected current source metadata or reviewed links.
    for link in before['links']:
        if set(seeds).intersection((link['source'],link['target'])):
            for key in (link['source'],link['target'],link['evidence']):
                if key in records and key not in chosen and len(chosen)<len(seeds)+limit:chosen.append(key)
            if all(key in chosen for key in (link['source'],link['target'],link['evidence'])):linked.append(link)
    evidence=[]
    for key in chosen:
        row=records.get(key)
        if row is None:raise ValueError('missing_grounded_record')
        # ponytail: literal bounded passage extraction; no unsupported semantic answer claims.
        passages=[s for s in re.split(r'(?<=[.!?])\s+|\n+',row['text'][:12000]) if s.strip()]
        quote=max(passages,key=lambda s:len(terms.intersection(re.findall(r'\w+',s.casefold()))),default=row['title'])[:1200]
        evidence.append({'id':key,'revision':row['revision'],'uri':row['uri'],'title':row['title'],'quote':quote,'basis':'retrieval' if key in seeds else 'reviewed_or_source_link'})
    identity=[];mentions=[]
    for a,b in combinations(evidence,2):
        if a['uri']==b['uri'] and len(identity)<100:
            identity.append({'endpoints':[{k:x[k] for k in ('id','revision')} for x in (a,b)],'basis':'identical_uri_candidate_not_identity_proof','automatic_merge':False})
        for x,y in ((a,b),(b,a)):
            if x['uri']!=y['uri'] and y['uri'] in x['quote'] and len(mentions)<100:
                mentions.append({'source':{'id':x['id'],'revision':x['revision']},'target':{'id':y['id'],'revision':y['revision']},'evidence':{'id':x['id'],'revision':x['revision']},'relation':'mentions_uri','quote':x['quote'],'review_required':True})
    after=w.graph(data,collections,links=links,expected=expected)
    if any(before[k]!=after[k] for k in ('nodes','links','unresolved_source_edges')):
        raise ValueError('graph_source_changed')
    return {'evidence':evidence,'reviewed_links':linked,'identity_candidates':identity,'relationship_candidates':mentions,
            'basis':'extractive_current_scoped_evidence_not_generative_answer','retrieval':'shared_model_hybrid' if bundle else 'lexical','automatic_merge':False,'cross_scope_rank_calibration':False}


def guard(baseline,candidate,max_case_regressions=0,max_latency_ratio=2.0):
    """Conservative per-case regression guard. Never installs or promotes a model."""
    if type(max_case_regressions) is not int or not 0<=max_case_regressions<=1000 or type(max_latency_ratio) not in (int,float) or not math.isfinite(max_latency_ratio) or max_latency_ratio<1:
        raise ValueError('invalid_regression_budget')
    for key in ('schema_version','dataset_sha256','split_sha256','task'):
        if baseline[key]!=candidate[key]:raise ValueError('benchmark_cohort_changed')
    if baseline['schema_version']!=1 or any(not re.fullmatch('[0-9a-f]{64}',baseline[k]) for k in ('dataset_sha256','split_sha256')):raise ValueError('invalid_benchmark_identity')
    def rows(report):
        raw=report['per_case'];result={}
        if not isinstance(raw,list) or not 1<=len(raw)<=1000:raise ValueError('invalid_benchmark_rows')
        for item in raw:
            key=item['id'];score=item['score'];seconds=item['seconds']
            if not isinstance(key,str) or not key or key in result or type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1 or type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<0:raise ValueError('invalid_benchmark_row')
            recall=item.get('recall')
            if recall is not None and (type(recall) not in (int,float) or not math.isfinite(recall) or not 0<=recall<=1):raise ValueError('invalid_recall')
            result[key]=(score,seconds,recall)
        return result
    a,b=rows(baseline),rows(candidate)
    if a.keys()!=b.keys():raise ValueError('benchmark_cases_changed')
    if any((a[k][2] is None)!=(b[k][2] is None) for k in a):raise ValueError('benchmark_metric_changed')
    change=statistics.mean(b[k][0]-a[k][0] for k in a)
    regressed=sum(b[k][0]<a[k][0] or (a[k][2] is not None and b[k][2]<a[k][2]) for k in a)
    latency=statistics.median(v[1] for v in b.values());base_latency=statistics.median(v[1] for v in a.values())
    reasons=[]
    if change<0 or regressed>max_case_regressions:reasons.append('quality_regression')
    if latency>max_latency_ratio*base_latency:reasons.append('latency_budget_exceeded')
    return {'baseline_sha256':w.canonical_hash(baseline),'candidate_sha256':w.canonical_hash(candidate),'mean_change':change,
            'regressed_cases':regressed,'median_latency_seconds':latency,'baseline_median_latency_seconds':base_latency,'reasons':reasons,
            'decision':'hold' if reasons else 'eligible_for_human_review','automatic_promotion':False,
            'remediation':'review_failed_cases_and_restore_last_qualified_pin; no automated replacement' if reasons else 'compare resource cost and review before promotion'}


def evaluation_history(reports,max_case_regressions=0,max_latency_ratio=2.0):
    """Compare explicit ordered report snapshots against the frozen baseline and predecessor."""
    if not 2<=len(reports)<=20:raise ValueError('select_2_to_20_reports')
    entries=[]
    for i,r in enumerate(reports[1:],1):
        baseline=guard(reports[0],r,max_case_regressions,max_latency_ratio)
        predecessor=guard(reports[i-1],r,max_case_regressions,max_latency_ratio)
        entries.append({'sequence':i,'provider':r['provider'],'baseline':baseline,'predecessor':predecessor,
                        'decision':'hold' if 'hold' in (baseline['decision'],predecessor['decision']) else 'eligible_for_human_review'})
    return {'basis':'explicit_operator_order_same_frozen_cohort','entries':entries,'automatic_promotion':False,'automatic_remediation':False}


def review_queue(data,paths):
    """Selected plan/workflow files only; no implicit directory scan or approval."""
    if len(paths)>20:raise ValueError('review_queue_limit')
    f=w.module_owner('forge');result=[]
    for path in paths:
        content=w.checked_file(path,limit=1024*1024);doc=json.loads(content)
        if 'steps' in doc:
            if doc!=f.make_workflow(doc['steps']):raise ValueError('workflow_changed')
            plans=doc['steps'];identity=doc['workflow_id']
        else:
            f.validate_plan(doc);plans=[doc];identity=doc['plan_id']
        steps=[]
        for p in plans:
            prior=f.lookup_receipt(p['plan_id'],data)
            if prior:status=prior['status']
            else:
                try:f.validate_bindings(p);status='ready_for_review'
                except (ValueError,OSError):status='stale_or_unavailable'
            steps.append({'plan_id':p['plan_id'],'status':status,'executable':Path(p['argv'][0]).name,'input_count':len(p['inputs'])})
        result.append({'id':identity,'file_sha256':hashlib.sha256(content).hexdigest(),'steps':steps,'execution_authorized':False})
    return result


def console_actions(data,collections,*,archive_catalogues=(),session=None,queue=(),links=None,expected=None,
                    source='manual-ui',portal_search=None):
    """Share selected scopes and manual actions between the CLI and web console."""
    import uuid
    from datetime import datetime,timezone
    if collections or archive_catalogues:w.graph(data,collections,archive_catalogues,archive_query='aegis' if archive_catalogues else None,links=links,expected=expected)
    if queue:review_queue(data,queue)
    motion=w.module_owner('motion')
    if session:motion.session_path(data,session)
    def current_session():
        if session is None:raise ValueError('no_session_selected')
        path=motion.session_path(data,session)
        if not path.exists():return {'session':session,'revision':'none','document':None}
        health=motion.session_health(data,session);head=health['head']
        return {'session':session,'revision':head,'document':motion.load_session(data,session,head)}
    def manual_record(args):
        if args['kind'] not in {'task_start','task_pause','task_resume','task_complete','step'}:raise ValueError('unsupported_manual_event')
        state=current_session()
        if state['revision']!=args['expected']:raise ValueError('stale_session_revision')
        now=datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z')
        doc=state['document'] or {'schema_version':motion.SCHEMA,'events':[]}
        event={key:args[key] for key in ('kind','actor','case','task','label')};event.update(id=uuid.uuid4().hex,at=now,source=source)
        doc={**doc,'events':[*doc['events'],event],'snapshot_at':now}
        return motion.record(data,session,args['expected'],doc)
    # One catalogue defines the exact argument names accepted by both interfaces.
    catalogue = {
        'actions': ((), 'workbench', 'read_only', 'none', True),
        'status': ((), 'workbench', 'read_only', 'none', True),
        'search': (('query',), 'archive / knowledge', 'read_only', 'collection or archive catalogue', bool(collections or archive_catalogues)),
        'archive-search': (('query',), 'archive', 'read_only', 'archive catalogue', bool(archive_catalogues)),
        'knowledge-search': (('query',), 'knowledge', 'read_only', 'collection', bool(collections)),
        'proposals': (('collection',), 'knowledge', 'read_only', 'collection', bool(collections)),
        'calendar-window': (('collection', 'start', 'end', 'buffer_minutes'), 'knowledge', 'read_only', 'collection', bool(collections)),
        'motion-summary': ((), 'motion', 'read_only', 'session', bool(session)),
        'grounded': (('query',), 'knowledge', 'read_only', 'collection', bool(collections)),
        'graph': ((), 'knowledge', 'read_only', 'collection', bool(collections)),
        'session': ((), 'motion', 'read_only', 'session', bool(session)),
        'record': (('expected', 'kind', 'actor', 'case', 'task', 'label'), 'motion', 'manual_observation', 'session', bool(session)),
        'queue': ((), 'forge', 'read_only', 'review plan', bool(queue)),
    }
    def action(doc):
        if not isinstance(doc,dict):raise ValueError('object_required')
        name=doc.get('action');args={k:v for k,v in doc.items() if k!='action'}
        if not isinstance(name,str) or name not in catalogue or args.keys()!=set(catalogue[name][0]):raise ValueError('unsupported_action_or_fields')
        if not w.verify()['ok']:raise ValueError('suite_integrity_failed')
        if name=='actions':
            return {'schema_version':1,'execution_enabled':False,'actions':[
                {'name':key,'fields':list(fields),'module':module,'effect':effect,'scope':scope,'scope_selected':selected}
                for key,(fields,module,effect,scope,selected) in catalogue.items()]}
        if name=='status':
            status = {'collections':list(collections),'archive_catalogues':len(archive_catalogues),
                      'session':session,'queue_files':len(queue),'modules':list(w.config()['modules']),
                      'execution_enabled':False}
            if portal_search is not None:
                status['portal_search'] = portal_search
            return status
        if name=='search':return w.selected_search(data,args['query'],collections,archive_catalogues,10)
        if name in ('archive-search', 'knowledge-search'):
            if not catalogue[name][4]:raise ValueError('scope_not_selected')
            return w.selected_search(data,args['query'],collections if name=='knowledge-search' else [],
                                     archive_catalogues if name=='archive-search' else [],10)
        if name in ('proposals', 'calendar-window'):
            collection=args['collection']
            if not isinstance(collection,str) or collection not in collections:raise ValueError('collection_not_selected')
            with w.selected_collections(data,[collection]) as selected:
                owner=selected[0][1]
                report=owner.proposals() if name=='proposals' else owner.calendar_window(args['start'],args['end'],args['buffer_minutes'])
            return {'collection':collection,'report':report,'external_effects':False}
        if name=='motion-summary':
            state=current_session()
            doc=state['document']
            report=None
            if doc is not None:
                events,_=motion.prepare(doc)
                report=motion.analyse(events,doc.get('snapshot_at'))
            return {'session':state['session'],'revision':state['revision'],'report':report,'external_effects':False}
        if name=='grounded':return grounded(data,args['query'],collections,links=links,expected=expected)
        if name=='graph':return w.graph(data,collections,links=links,expected=expected)
        if name=='session':return current_session()
        if name=='record':return manual_record(args)
        return review_queue(data,queue)
    return action


def make_server(data,collections,*,archive_catalogues=(),session=None,queue=(),links=None,expected=None,
                port=0,portal_search_url=None,portal_query_param=None):
    """Loopback interface. Fixed scopes, explicit manual event entry, no execution route."""
    import secrets
    import hmac
    from http.server import HTTPServer,BaseHTTPRequestHandler
    if type(port) is not int or not 0<=port<=65535:raise ValueError('invalid_port')
    portal_search = None
    if portal_query_param is not None:
        if portal_search_url is None:
            raise ValueError('portal_search_url_required')
        if (not isinstance(portal_query_param, str) or not 1 <= len(portal_query_param) <= 128
                or not portal_query_param.isprintable() or any(c.isspace() for c in portal_query_param)):
            raise ValueError('invalid_portal_query_param')
    if portal_search_url is not None:
        w.module_owner('knowledge').check_browser_source_url(portal_search_url)
        portal_search = {'url': portal_search_url, 'query_param': portal_query_param}
    action=console_actions(data,collections,archive_catalogues=archive_catalogues,session=session,
                           queue=queue,links=links,expected=expected,portal_search=portal_search)
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(15)
        def log_message(self,*args):pass
        def send_data(self,code,body,kind):
            self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(body)
        def json_response(self,code,value):self.send_data(code,json.dumps(value,ensure_ascii=False,allow_nan=False).encode(),'application/json; charset=utf-8')
        def host_ok(self):return self.headers.get_all('Host')==[self.server.host]
        def do_GET(self):
            if not self.host_ok():return self.json_response(403,{'error':'invalid_host'})
            routes={'/':('ui/index.html','text/html; charset=utf-8'),'/app.js':('ui/app.js','text/javascript; charset=utf-8')}
            if self.path not in routes:return self.json_response(404,{'error':'not_found'})
            path,kind=routes[self.path];self.send_data(200,(ROOT/path).read_bytes(),kind)
        def do_POST(self):
            if (not self.host_ok() or self.headers.get_all('Origin')!=['http://'+self.server.host]
                or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+self.server.token)):
                return self.json_response(403,{'error':'scope_or_token_refused'})
            if self.path!='/api' or self.headers.get('Content-Type')!='application/json' or self.headers.get('Transfer-Encoding'):
                return self.json_response(400,{'error':'invalid_request'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=65536:raise ValueError('request_size')
                value=json.loads(self.rfile.read(n));result=action(value);self.json_response(200,result)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
                self.json_response(400,{'error':type(error).__name__,'detail':str(error)[:160] if isinstance(error,ValueError) else 'request refused'})
    server=HTTPServer(('127.0.0.1',port),Handler);server.token=secrets.token_urlsafe(32);server.host='127.0.0.1:'+str(server.server_port)
    return server
