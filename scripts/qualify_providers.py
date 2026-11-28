#!/usr/bin/env python3
"""Explicit bounded smoke oracles for reviewed native process providers, no downloads."""
import argparse
from decimal import Decimal
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('wb',ROOT/'workbench.py');w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
PROVIDERS={
 'rust4pm':('85179f2aa80ba0be2bc0855c6c21d771c58264c9','r4pm'),
 'mailweft':('a45d4a8cdbd9a52073cb3acac0ff015dcf420176','mailweft'),
 'dapane':('b6aa4fae15a2b87654f9eab779fda19d24772fb9','dapane'),
 'kairos':('5562bbfc2da9a0149c94de60ace847809ebc103a','kairo-ecs-cli')}


def oracle(provider,result,expected=None):
    if provider=='rust4pm':
        if type(result) is not int or type(expected) is not int or result!=expected:raise ValueError('ocel_count_mismatch')
    elif provider=='mailweft':
        log=result['result']['conversion']['log'];events=log['events'];ids=[e['id'] for e in events]
        if not isinstance(events,list) or type(expected) is not int or not expected>0 or len(ids)!=expected or len(set(ids))!=len(ids):raise ValueError('mailweft_event_count_or_identity_mismatch')
        objects={x['id'] for x in log['objects']}
        if any(rel['objectId'] not in objects for event in events for rel in event['relationships']):raise ValueError('mailweft_dangling_object_reference')
    elif provider=='dapane':
        if Decimal(str(result['totals']['rounded']))!=Decimal('150.00'):raise ValueError('dapane_fixture_total_mismatch')
    elif provider=='kairos':
        s=result['summary.json'];c=result['replay-comparison.json']
        if s['scenario_id']!='factory_bottleneck_v1' or s['event_count']!=4 or s['observed_kind_order']!=[1,2,4,3] or s['summary_hash']!='1d53b73b244a84de' or c['status']!='matched' or c['comparison_basis']!='expected_kind_order' or c['summary_hash']!=s['summary_hash']:
            raise ValueError('kairos_replay_mismatch')
    else:raise ValueError('unknown_provider')


def run_provider(provider,exe,expected_exe,input_path,expected_input,aux=None,expected_aux=None,expected_events=None):
    exe=Path(exe).absolute();source=Path(input_path).absolute()
    if not re.fullmatch('[0-9a-f]{64}',expected_exe) or not exe.is_file() or any(p.is_symlink() for p in (exe,*exe.parents)) or w.sha256(exe)!=expected_exe:raise ValueError('reviewed_native_executable_required')
    raw=w.checked_file(source,limit=8*1024*1024)
    if hashlib.sha256(raw).hexdigest()!=expected_input:raise ValueError('reviewed_fixture_digest_mismatch')
    if provider in ('mailweft','kairos'):
        aux=Path(aux).absolute();other=w.checked_file(aux,limit=8*1024*1024)
        if hashlib.sha256(other).hexdigest()!=expected_aux:raise ValueError('reviewed_aux_fixture_digest_mismatch')
    elif aux or expected_aux:raise ValueError('unexpected_aux_fixture')
    start=time.monotonic()
    # Only an explicitly reviewed synthetic fixture; not an isolation sandbox.
    with tempfile.TemporaryDirectory(prefix='aegis-provider-') as name:
        tmp=Path(name)
        def command(args):
            # Preserve no provider stdout on disk; the temporary output is size-checked after execution.
            out=tmp/'stdout';err=tmp/'stderr'
            with out.open('wb') as o,err.open('wb') as e:
                p=subprocess.run([str(exe),*map(str,args)],cwd=tmp,stdout=o,stderr=e,stdin=subprocess.DEVNULL,timeout=60,check=False)
            if p.returncode!=0:raise ValueError('native_provider_failed')
            return w.checked_file(out,tmp,limit=8*1024*1024)
        if provider=='rust4pm':
            # Motion-produced OCEL: compare against input event identity, not merely process exit.
            obj=json.loads(raw);events=obj['events'];ids=[e['id'] for e in events]
            if not ids or len(set(ids))!=len(ids):raise ValueError('invalid_ocel_fixture')
            command(['num_events','--ocel',source,tmp/'count.json']);result=json.loads(w.checked_file(tmp/'count.json',tmp,limit=1024));expected_events=len(ids)
        elif provider=='mailweft':
            result=w.module_owner('motion').mailweft(exe,expected_exe,source,aux)
        elif provider=='dapane':
            result=json.loads(command(['evaluate',source]))
        else:
            output=tmp/'replay';command(['replay','--scenario',source,'--seed-manifest',aux,'--output',output]);result={f:json.loads(w.checked_file(output/f,tmp,limit=1024*1024)) for f in ('manifest.json','summary.json','replay-comparison.json','resumability-plan.json')}
        oracle(provider,result,expected_events)
    if w.sha256(exe)!=expected_exe or w.sha256(source)!=expected_input or (aux and w.sha256(aux)!=expected_aux):raise ValueError('provider_or_fixture_changed')
    return {'provider':provider,'reviewed_source_revision':PROVIDERS[provider][0],'source_build_attested':False,'executable_sha256':expected_exe,'fixture_sha256':expected_input,'aux_sha256':expected_aux,'result_sha256':w.canonical_hash(result),'elapsed_seconds':time.monotonic()-start,'status':'bounded_native_smoke_oracle_passed','qualification':'synthetic_fixture_only_not_production_or_source_provenance'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--provider',choices=PROVIDERS);p.add_argument('--executable');p.add_argument('--expect-executable');p.add_argument('--input');p.add_argument('--expect-input');p.add_argument('--aux');p.add_argument('--expect-aux');p.add_argument('--expect-events',type=int);p.add_argument('--synthetic-fixture-reviewed',action='store_true');a=p.parse_args()
    if not w.verify()['ok']:raise ValueError('suite_integrity_failed')
    if a.provider is None:result={k:{'reviewed_source_revision':v[0],'executable':shutil.which(v[1]),'status':'not_executed'} for k,v in PROVIDERS.items()}
    else:
        if not a.synthetic_fixture_reviewed or not all((a.executable,a.expect_executable,a.input,a.expect_input)):raise ValueError('reviewed_synthetic_fixture_and_executable_required')
        result=run_provider(a.provider,a.executable,a.expect_executable,a.input,a.expect_input,a.aux,a.expect_aux,a.expect_events)
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main()
