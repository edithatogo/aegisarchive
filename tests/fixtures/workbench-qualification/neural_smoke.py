"""Fixture-only evaluation of the existing pinned Archive inference adapters."""
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from portable import provision_native as native
from portable import provision_models as provision
from portable.gguf_embeddings import GGUFEmbedder
from portable.intelligence import LocalTools

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    root = Path(os.environ['RUNNER_TEMP']) / 'workbench-models'
    fixture = Path(__file__).with_name('cohort.json')
    data = json.loads(fixture.read_text())
    assert len(data['documents']) == 8 and len(data['holdout']) == 8
    assert len(data['generation']) == 6
    lock = provision.load_lock(ROOT/'portable/model-lock.json')
    audit = provision.audit_cache(lock, root/'weights', {'embeddings','scout'})
    if not audit['complete']:
        raise ValueError('selected model assets did not verify')
    sources = []
    name, digest = native.LLAMA['Linux']
    archive = native.fetch('https://github.com/ggml-org/llama.cpp/releases/download/b10819/'+name,
                           root/name, digest, sources)
    native.unpack(archive, root/'raw')
    native.normalize(root/'raw', root/'runtime')
    native.fetch('https://raw.githubusercontent.com/ggml-org/llama.cpp/6a1a922d269908a29cbd4b49c27e6a8e7fd10fae/LICENSE',
                 root/'runtime/LICENSE','94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d',sources)
    assets = {}
    for key, binary in [('llama','llama-cli'),('llama_server','llama-server')]:
        matches = list((root/'runtime').rglob(binary))
        if len(matches) != 1:
            raise ValueError('native binary missing or ambiguous')
        assets[key] = matches[0]
    for key, role in [('bge','embeddings'),('scout','scout')]:
        entry = next(f for m in lock['models'] if m['role']==role for f in m['files'] if f['path'].endswith('.gguf'))
        assets[key] = root/'weights'/entry['path']
    os.environ['LD_LIBRARY_PATH'] = str(assets['llama'].parent)
    manifest = root/'manifest.json'
    records = {key:{'path':path.relative_to(root).as_posix(),'sha256':sha(path)} for key,path in assets.items()}
    manifest.write_text(json.dumps({'assets':records}))
    docs = data['documents']
    rows = []
    with GGUFEmbedder(manifest) as encoder:
        vectors = [encoder.encode(row['text']) for row in docs]
        for case in data['holdout']:
            start = time.perf_counter()
            vector = encoder.encode(case['text'],query=True)
            scores = [sum(a*b for a,b in zip(vector,v,strict=True)) for v in vectors]
            rank = sorted(range(len(docs)), key=lambda i:(-scores[i],docs[i]['id']))[:3]
            elapsed = time.perf_counter()-start
            hits = [i+1 for i,j in enumerate(rank) if docs[j]['id'] in case['gold']]
            rows.append({'id':case['id'],'rank':[docs[i]['id'] for i in rank],
                         'recall':len(hits)/len(case['gold']),
                         'mrr':1/hits[0] if hits else 0,
                         'nearest_label_correct':docs[rank[0]]['label']==case['label'],
                         'seconds':elapsed})
    report = {'scope':'provider_only_native_fixture_benchmark',
              'cohort_sha256':sha(fixture),'runtime_archive_sha256':digest,
              'assets':records,'retrieval':rows,
              'recall_at_3':statistics.mean(r['recall'] for r in rows),
              'mrr_at_3':statistics.mean(r['mrr'] for r in rows),
              'nearest_label_accuracy':statistics.mean(r['nearest_label_correct'] for r in rows),
              'median_retrieval_seconds':statistics.median(r['seconds'] for r in rows),
              'generation':[],'native_sandbox_qualified':False,'cross_encoder_reranker_executed':False,
              'generated_code_executed':False}
    target = root/'report.json'
    def save():
        target.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    save()
    tools = LocalTools(manifest)
    for case in data['generation']:
        start = time.perf_counter()
        answer = tools.generate(case['prompt'],'scout',max_tokens=64)
        report['generation'].append({'id':case['id'],'task':case['task'],
            'exact_match':answer.strip().casefold()==case['expected'].strip().casefold(),
            'response_sha256':hashlib.sha256(answer.encode()).hexdigest(),
            'seconds':time.perf_counter()-start})
        save()
    report['completed']=True
    save()
    print(json.dumps(report,indent=2,allow_nan=False))

if __name__ == '__main__':
    main()
