#!/usr/bin/env python3
"""A small composition root for independent Aegis capabilities."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sqlite3
import tempfile
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def config():
    return json.loads((ROOT / 'suite.json').read_text(encoding='utf-8'))


def git(*arguments, cwd=ROOT):
    return subprocess.run(['git', '-C', str(cwd), *arguments], check=True,
                          capture_output=True, text=True, timeout=30).stdout.strip()


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify():
    """Git pins for a checkout; complete hash inventory for an exported bundle."""
    manifest = ROOT / 'release-manifest.json'
    if manifest.exists():
        expected = json.loads(manifest.read_text())
        failures = []
        inventory = list(ROOT.rglob('*'))
        failures.extend({'file': path.relative_to(ROOT).as_posix(), 'reason': 'symlink_refused'}
                        for path in inventory if path.is_symlink())
        actual = {path.relative_to(ROOT).as_posix() for path in inventory if path.is_file()}
        listed = set(expected['files']) | {'release-manifest.json'}
        for relative, record in expected['files'].items():
            parts = PurePosixPath(relative)
            if (parts.is_absolute() or '..' in parts.parts or str(parts) != relative
                    or '\\' in relative or ':' in relative):
                failures.append({'file': relative, 'reason': 'invalid_manifest_path'})
                continue
            path = ROOT / relative
            if (not path.resolve().is_relative_to(ROOT) or
                    any(item.is_symlink() for item in (path, *path.parents) if item != ROOT and ROOT in item.parents)
                    or not path.is_file() or path.stat().st_size != record['bytes']
                    or sha256(path) != record['sha256']):
                failures.append({'file': relative, 'reason': 'missing_or_changed'})
        failures.extend({'file': relative, 'reason': 'unexpected_file'} for relative in sorted(actual - listed))
        return {'ok': not failures, 'mode': 'exported_inventory', 'failures': failures,
                'publisher_signature': 'not_supplied', 'revisions': expected['revisions']}
    failures, revisions = [], {}
    for name, module in config()['modules'].items():
        path = ROOT / module['path']
        try:
            record = git('ls-files', '--stage', '--', module['path']).split()
            if len(record) != 4 or record[0] != '160000':
                raise ValueError('not_a_git_submodule')
            observed = git('rev-parse', 'HEAD', cwd=path)
            revisions[name] = observed
            if (path.is_symlink() or not path.resolve().is_relative_to(ROOT)
                    or any(parent.is_symlink() for parent in path.parents if parent != ROOT and ROOT in parent.parents)
                    or observed != record[1]):
                raise ValueError('submodule_revision_mismatch')
            if git('status', '--porcelain', '--untracked-files=no', cwd=path):
                raise ValueError('submodule_tracked_changes')
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            failures.append({'module': name, 'reason': str(error) if isinstance(error, ValueError) else 'git_or_checkout_unavailable'})
    return {'ok': not failures, 'mode': 'gitlinks', 'failures': failures, 'revisions': revisions}


def data_root(value):
    path = Path(value).expanduser().resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError('data_root_must_be_outside_application')
    return path


def module_command(name, data, arguments):
    modules = config()['modules']
    if name not in modules:
        raise ValueError('unknown_module')
    module = modules[name]
    directory = ROOT / module['path']
    selected_root = data / 'aegisarchive' if name == 'archive' else data
    command = [sys.executable, '-I', '-B', str(directory / module['entrypoint']), '--data-root', str(selected_root)]
    if name == 'knowledge':
        command += ['--archive-root', str(ROOT / modules['archive']['path'])]
    return [*command, *arguments]


def doctor(data):
    verification = verify()
    providers = {'status': 'not_probed_due_to_integrity_failure'}
    if verification['ok']:
        probe = subprocess.run(module_command('forge', data, ['doctor']), capture_output=True,
                               text=True, timeout=15, check=False)
        providers = json.loads(probe.stdout) if probe.returncode == 0 else {'status': 'probe_failed'}
    parent = data
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    return {'schema_version': 1, 'platform': platform.system(), 'python': platform.python_version(),
            'suite': verification, 'data_root': str(data),
            'data_parent_writable': os.access(parent, os.W_OK), 'providers': providers,
            'archive_runtime_requirement': config()['archive_runtime_requirement'],
            'native_acceptance': 'not_established_by_this_probe',
            'network_requests': 0, 'admin_rights_requested': False}


def maintain(data, repair_derived=False):
    """Read-only by default; explicit repair reconstructs only derived indexes."""
    report = doctor(data)
    findings = [{'kind': 'module_integrity', 'evidence': item, 'action': 'restore_reviewed_pin'}
                for item in report['suite']['failures']]
    collection_root = data / 'knowledge'
    collections = []
    repairs=[]
    if report['suite']['ok'] and collection_root.is_dir():
        for directory in sorted(collection_root.iterdir()):
            if directory.is_symlink() or not (directory / 'state.sqlite3').is_file():
                continue
            process = subprocess.run(module_command('knowledge', data, ['--collection', directory.name, 'health']),
                                     capture_output=True, text=True, timeout=30, check=False)
            health = json.loads(process.stdout) if process.returncode == 0 else {'ok': False, 'reason': 'health_failed'}
            if health.get('ok') and health.get('lexical_index',{}).get('consistent') is False:
                if repair_derived:
                    repaired=child_json(module_command('knowledge',data,['--collection',directory.name,'rebuild-index']))
                    repairs.append({'collection':directory.name,'derived_only':True,'result':repaired})
                    health=child_json(module_command('knowledge',data,['--collection',directory.name,'health']))
                else:
                    findings.append({'kind':'derived_index_inconsistent','collection':directory.name,'action':'explicit_rebuild_index'})
            collections.append({'collection': directory.name, 'health': health})
            if not health.get('ok') or health.get('stale_embeddings'):
                findings.append({'kind': 'knowledge_health', 'collection': directory.name,
                                 'action': 'verify_backup_or_reimport; explicitly_rebuild_model_derivatives'})
    sessions = []
    session_root = data / 'motion-sessions'
    if report['suite']['ok'] and session_root.is_dir():
        if session_root.is_symlink():
            findings.append({'kind':'motion_session_health','action':'review_linked_session_root'})
            sessions.append({'health':{'ok':False,'reason':'linked_session_root'}})
        else:
            for path in sorted(session_root.glob('*.sqlite3')):
                try:
                    result = subprocess.run(module_command('motion',data,['health-session',path.stem]),
                                            capture_output=True,text=True,timeout=30,check=False)
                    health = json.loads(result.stdout) if result.returncode == 0 else {'ok':False,'reason':'health_failed'}
                except (ValueError, OSError, subprocess.SubprocessError):
                    health = {'ok':False,'reason':'health_failed'}
                sessions.append({'session':path.stem,'health':health})
                if not health.get('ok'):
                    findings.append({'kind':'motion_session_health','session':path.stem,'action':'restore_verified_backup_or_review_source; no automatic reset'})
    forge_health = None
    if report['suite']['ok']:
        try:
            probe = subprocess.run(module_command('forge',data,['health']),capture_output=True,text=True,timeout=30,check=False)
            forge_health = json.loads(probe.stdout)
            if not isinstance(forge_health,dict) or (probe.returncode != 0 and forge_health.get('ok') is not False):
                raise ValueError('invalid_forge_health')
        except (ValueError,OSError,subprocess.SubprocessError):
            forge_health = {'ok':False,'reason':'health_failed'}
        if not forge_health.get('ok'):
            findings.append({'kind':'forge_ledger_health','action':'restore_verified_backup_or_review_ledger; no automatic reset'})
        elif forge_health.get('review_required'):
            findings.append({'kind':'forge_operation_review','count':forge_health['review_required'],'action':'reconcile_recorded_outcomes; no automatic replay'})
    return {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(),
            'doctor': report, 'collections': collections, 'motion_sessions':sessions, 'forge_ledger':forge_health, 'findings': findings,
            'autonomous_source_mutations': 0, 'derived_repairs':repairs,
            'heuristics': ['rebuild_query_graph_from_current_records', 'invalidate_changed_embeddings',
                           'reject_stale_checkpoints', 'never_replay_ambiguous_effects',
                           'pin_provider_revisions', 'propose_improvements_against_holdout_evidence']}


def checked_file(path, root=None, limit=32*1024*1024):
    path=Path(path).absolute()
    if (root is not None and not path.resolve().is_relative_to(root.resolve())) or any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file():
        raise ValueError('unapproved_or_linked_evidence_file')
    with path.open('rb') as stream:
        content=stream.read(limit+1)
    if len(content)>limit: raise ValueError('evidence_file_limit')
    return content


def child_json(command):
    process=subprocess.run(command,check=False,capture_output=True,text=True,timeout=90)
    if process.returncode!=0:
        # Do not expose provider responses or private paths in a parent diagnostic.
        raise ValueError('selected_child_failed')
    return json.loads(process.stdout)


def selected_search(data, query, collections, archive_catalogues, limit):
    if not 1<=limit<=50 or not isinstance(query,str) or not query.strip() or len(query)>4096:
        raise ValueError('invalid_search_request')
    if not collections and not archive_catalogues: raise ValueError('explicit_search_scope_required')
    if len(collections)+len(archive_catalogues)>10 or len(set(collections))!=len(collections):
        raise ValueError('search_scope_limit_or_duplicates')
    scopes=[]
    for name in collections:
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',name): raise ValueError('invalid_collection_name')
        database=data/'knowledge'/name/'state.sqlite3'
        if not database.is_file() or any(p.is_symlink() for p in (database,*database.parents)):
            raise ValueError('selected_collection_unavailable')
        result=child_json(module_command('knowledge',data,['--collection',name,'search',query,'--limit',str(limit)]))
        scopes.append({'scope':'knowledge:'+name,**result})
    archive=ROOT/config()['modules']['archive']['path']
    terms=list(dict.fromkeys(re.findall(r'[^\W_]+',query)))[:64]
    for catalogue in archive_catalogues:
        path=Path(catalogue).absolute()
        if (not path.resolve().is_relative_to((data/'aegisarchive').resolve()) or not path.is_file() or any(p.is_symlink() for p in (path,*path.parents))):
            raise ValueError('selected_archive_catalogue_unavailable')
        # Use the Archive owner's current public eligibility rules. Never copy its contents into Knowledge.
        result=child_json([sys.executable,'-I','-B','-c',
            'import sys,json; sys.path.insert(0,sys.argv.pop(1)); from portable.document_search import SearchIndex; from portable.document_catalogue import Catalogue; c=Catalogue(sys.argv[1],read_only=True); hits=SearchIndex(c).search(sys.argv[2],limit=int(sys.argv[3])); print(json.dumps({"mode":"keyword","hits":[{k:v for k,v in h.items() if k not in ("text","locators")} | {"excerpt":h["text"][:1200]} for h in hits]})); c.close()',
            str(archive),str(path),' OR '.join('"'+term+'"' for term in terms),str(limit)]) if terms else {'mode':'keyword','hits':[]}
        scopes.append({'scope':'archive:'+path.relative_to(data/'aegisarchive').as_posix(),**result})
    return {'scopes':scopes,'ranking':'per_scope_not_cross_corpus_calibrated','external_effects':False}


def index_evidence(data, collection, observed_at, motion_receipt=None, forge_plan_id=None):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',collection): raise ValueError('invalid_collection_name')
    records=[]
    if motion_receipt:
        receipt=json.loads(checked_file(motion_receipt,limit=65536))
        names={'events.json','report.json','events.ocel.json','events.xes'}
        if not isinstance(receipt,dict) or receipt.get('status')!='complete' or not isinstance(receipt.get('sha256'),dict) or set(receipt['sha256'])!=names:
            raise ValueError('complete_motion_receipt_required')
        run=Path(receipt['directory']).absolute()
        if run.parent!=(data/'motion').absolute() or not run.is_dir() or any(p.is_symlink() for p in (run,*run.parents)):
            raise ValueError('motion_run_outside_selected_data')
        files={name:checked_file(run/name,data/'motion') for name in names}
        if any(hashlib.sha256(content).hexdigest()!=receipt['sha256'][name] for name,content in files.items()):
            raise ValueError('motion_receipt_hash_mismatch')
        report=json.loads(files['report.json'])
        if report.get('schema_version')!='aegis-motion/1' or not isinstance(report.get('tasks'),list) or len(report['tasks'])>1000:
            raise ValueError('motion_report_schema_or_task_limit')
        # Copy only selected observational summaries, not raw actor logs or source material.
        source='motion:'+run.name+':'+receipt['sha256']['report.json']
        for task in report['tasks']:
            metrics={key:task[key] for key in ('elapsed_seconds','active_seconds','idle_seconds','waiting_seconds','unknown_seconds','paused_seconds')}
            key=hashlib.sha256(json.dumps([source,task['task']],sort_keys=True).encode()).hexdigest()
            records.append({'id':key,'kind':'note','uri':(run/'report.json').as_uri()+'#'+key,
                'title':str(task['label'])[:4096], 'text':json.dumps({'task_label':task['label'],'status':task.get('status','complete'),
                    'metrics':metrics,'basis':'observational_not_causal'},sort_keys=True),
                'metadata':{'producer':'aegis-motion','artifact_sha256':receipt['sha256']['report.json'],'task_id':task['task'],'case_id':task['case']},
                'edges':[{'source':key,'relation':'part_of_run','target':source}]})
        records.append({'id':'summary','kind':'note','uri':(run/'report.json').as_uri(),'title':'Motion run '+run.name,
                        'text':json.dumps({'event_count':report['event_count'],'global_active_seconds':report['global_active_seconds'],'scope':report['scope']},sort_keys=True),
                        'metadata':{'producer':'aegis-motion','artifact_sha256':receipt['sha256']['report.json']},'edges':[{'source':source,'relation':'produced','target':source+':summary'}]})
        if 'reference_check' in report:
            check=report['reference_check']
            counts={key:check[key] for key in ('matched','deviated','not_assessable')}
            if any(type(n) is not int or not 0<=n<=1000 for n in counts.values()) or not re.fullmatch(r'[0-9a-f]{64}',check['reference_sha256']):
                raise ValueError('invalid_motion_reference_summary')
            records.append({'id':'sequence-comparison','kind':'note','uri':(run/'report.json').as_uri()+'#reference_check',
                            'title':'Motion reviewed sequence comparison','text':json.dumps({**counts,'basis':'explicit reviewed sequence comparison, observational not causal'},sort_keys=True),
                            'metadata':{'producer':'aegis-motion','artifact_sha256':receipt['sha256']['report.json'],'reference_sha256':check['reference_sha256']},
                            'edges':[{'source':'sequence-comparison','relation':'part_of_run','target':source}]})
    else:
        if not isinstance(forge_plan_id,str) or not re.fullmatch(r'[0-9a-f]{64}',forge_plan_id): raise ValueError('invalid_forge_plan_id')
        event=child_json(module_command('forge',data,['receipt-event',forge_plan_id]))
        receipt=event['data']
        if event.get('specversion')!='1.0' or receipt.get('plan_id')!=forge_plan_id or not re.fullmatch(r'[0-9a-f]{64}',event['id']):
            raise ValueError('forge_receipt_invalid')
        source='forge:'+forge_plan_id
        summary={key:receipt[key] for key in ('plan_id','status','returncode','execution_attempted','started_at','finished_at','elapsed_seconds') if key in receipt}
        records=[{'id':forge_plan_id,'kind':'note','uri':'urn:aegis:forge:'+forge_plan_id,'title':'Forge operation '+receipt['status'],
                  'text':json.dumps(summary,sort_keys=True),'metadata':{'producer':'aegis-forge','receipt_sha256':event['id'],'receipt_hash_basis':'canonical_receipt'},'edges':[]}]
    batch={'schema_version':1,'source':source,'observed_at':observed_at,'cursor_before':None,'cursor_after':None,'records':records,'tombstones':[]}
    batch['batch_id']=hashlib.sha256(json.dumps(batch,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='aegis-evidence-') as temporary:
        path=Path(temporary)/'tranche.json';path.write_text(json.dumps(batch,ensure_ascii=False),encoding='utf-8')
        result=child_json(module_command('knowledge',data,['--collection',collection,'import-batch',str(path)]))
    return {**result,'producer':'motion' if motion_receipt else 'forge','source_data_mutated':False,'receipt_authentication':'local_operator_selected_not_signed'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('AEGIS_DATA_ROOT', str(Path.home() / '.aegis-workbench')))
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('capabilities')
    commands.add_parser('verify')
    commands.add_parser('doctor')
    maintenance = commands.add_parser('maintain')
    maintenance.add_argument('--cloud-event', action='store_true')
    maintenance.add_argument('--repair-derived',action='store_true')
    search=commands.add_parser('search');search.add_argument('query');search.add_argument('--collection',action='append',default=[])
    search.add_argument('--archive-catalogue',action='append',default=[]);search.add_argument('--limit',type=int,default=10)
    evidence=commands.add_parser('index-evidence');evidence.add_argument('--collection',required=True);evidence.add_argument('--observed-at',required=True)
    choice=evidence.add_mutually_exclusive_group(required=True);choice.add_argument('--motion-receipt');choice.add_argument('--forge-plan-id')
    run = commands.add_parser('run'); run.add_argument('module', choices=tuple(config()['modules']))
    run.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    data = data_root(args.data_root)
    if args.command in ('search','index-evidence'):
        verification=verify()
        if not verification['ok']:
            print(json.dumps(verification,indent=2));return 2
        result=(selected_search(data,args.query,args.collection,args.archive_catalogue,args.limit) if args.command=='search'
                else index_evidence(data,args.collection,args.observed_at,args.motion_receipt,args.forge_plan_id))
        print(json.dumps(result,indent=2));return 0
    if args.command == 'run':
        result = verify()
        if not result['ok']:
            print(json.dumps(result, indent=2))
            return 2
        arguments = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
        option_arguments = arguments[:arguments.index('--')] if '--' in arguments else arguments
        protected = ['--data-root'] + (['--archive-root'] if args.module == 'knowledge' else [])
        if any(value.startswith('--') and any(option.startswith(value.split('=', 1)[0])
               for option in protected) for value in option_arguments):
            raise ValueError('set_data_root_on_workbench_not_child')
        return subprocess.call(module_command(args.module, data, arguments))
    result = (config() if args.command == 'capabilities' else verify() if args.command == 'verify'
              else doctor(data) if args.command == 'doctor' else maintain(data,args.repair_derived))
    failed = (result.get('ok') is False or result.get('suite', {}).get('ok') is False
              or result.get('doctor', {}).get('suite', {}).get('ok') is False
              or any(not item['health'].get('ok') or item['health'].get('lexical_index',{}).get('consistent') is False for item in result.get('collections', []))
              or any(not item['health'].get('ok') for item in result.get('motion_sessions', []))
              or (result.get('forge_ledger') is not None and not result['forge_ledger'].get('ok')))
    if args.command == 'maintain' and args.cloud_event:
        content = json.dumps(result, sort_keys=True, separators=(',', ':')).encode()
        result = {'specversion': '1.0', 'id': hashlib.sha256(content).hexdigest(),
                  'source': 'urn:aegis:workbench', 'type': 'org.aegis.maintenance.reported',
                  'time': result['observed_at'], 'datacontenttype': 'application/json', 'data': result}
    print(json.dumps(result, indent=2))
    return 2 if failed else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(json.dumps({'error': type(error).__name__, 'detail': str(error)[:200]}), file=sys.stderr)
        sys.exit(2)
