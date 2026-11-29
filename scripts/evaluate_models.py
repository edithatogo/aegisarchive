#!/usr/bin/env python3
"""Optional actual classical baselines and explicit native-generation qualification."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import time
import sys

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('workbench_eval',ROOT/'workbench.py')
w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)


def load(path):
    raw=w.checked_file(path,limit=1024*1024);d=json.loads(raw)
    if d['schema_version']!=1:raise ValueError('invalid_dataset_version')
    ids=[row['id'] for group in ('documents','train','holdout','generation') for row in d[group]]
    if not ids or len(set(ids))!=len(ids) or len(ids)>1000:raise ValueError('invalid_case_identity')
    train={row['text'].casefold().strip() for row in d['train']}
    if train.intersection(row['text'].casefold().strip() for row in d['holdout']):raise ValueError('train_holdout_overlap')
    docs={r['id'] for r in d['documents']};labels={r['label'] for r in d['train']}
    if len(docs)<3 or not d['holdout'] or len(labels)<2 or any(not set(r['gold'])<=docs or not r['gold'] or r['label'] not in labels for r in d['train']+d['holdout']):raise ValueError('invalid_labels')
    return d,hashlib.sha256(raw).hexdigest()


def report(dataset,split,task,provider,rows,**metadata):
    return {'schema_version':1,'dataset_sha256':dataset,'split_sha256':split,'task':task,'provider':provider,
            'per_case':rows,'mean_score':statistics.mean(r['score'] for r in rows),'median_seconds':statistics.median(r['seconds'] for r in rows),**metadata}


def classical(d,dataset):
    # Optional development evaluation only. No new mandatory runtime dependency.
    import numpy as np
    import sklearn
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.decomposition import TruncatedSVD
    from sklearn.preprocessing import normalize
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import MultinomialNB
    docs=d['documents'];train=d['train'];hold=d['holdout'];split=w.canonical_hash({'train':train,'holdout':hold,'documents':docs})
    t0=time.perf_counter()
    vec=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True).fit([x['text'] for x in docs+train]);D=vec.transform([x['text'] for x in docs]);T=vec.transform([x['text'] for x in train])
    svd=TruncatedSVD(n_components=min(6,len(docs)-1),random_state=42).fit(D);E=normalize(svd.transform(D))
    def lexical(q):return (q@D.T).toarray()[0]
    def semantic(q):return (normalize(svd.transform(q))@E.T)[0]
    def features(q):return np.column_stack((lexical(q),semantic(q)))
    X=np.concatenate([features(T[i]) for i in range(len(train))]);y=[int(doc['id'] in row['gold']) for row in train for doc in docs]
    reranker=LogisticRegression(random_state=42).fit(X,y);nb=MultinomialNB().fit(T,[r['label'] for r in train]);lr=LogisticRegression(random_state=42).fit(T,[r['label'] for r in train])
    fit=time.perf_counter()-t0;results=[]
    for provider,score_fn in [('tfidf',lexical),('lsa_svd',semantic),('logistic_pair_reranker',lambda q:reranker.predict_proba(features(q))[:,1])]:
        rows=[]
        for case in hold:
            start=time.perf_counter();scores=score_fn(vec.transform([case['text']]));rank=sorted(range(len(docs)),key=lambda i:(-scores[i],docs[i]['id']))[:3];seconds=time.perf_counter()-start
            pos=[i+1 for i,x in enumerate(rank) if docs[x]['id'] in case['gold']]
            rows.append({'id':case['id'],'score':1/pos[0] if pos else 0,'recall':len(pos)/len(case['gold']),'seconds':seconds})
        results.append(report(dataset,split,'retrieval_mrr_at_3',provider,rows,recall_at_3=statistics.mean(r['recall'] for r in rows)))
    for name,model in [('multinomial_nb',nb),('logistic_classifier',lr)]:
        rows=[]
        for case in hold:
            start=time.perf_counter();prediction=model.predict(vec.transform([case['text']]))[0];seconds=time.perf_counter()-start
            rows.append({'id':case['id'],'score':float(prediction==case['label']),'seconds':seconds})
        results.append(report(dataset,split,'classification_accuracy',name,rows))
    return {'basis':d['basis'],'sklearn_version':sklearn.__version__,'python':sys.version.split()[0],'fit_seconds_total':fit,'train_cases':len(train),'holdout_cases':len(hold),'reports':results,'native_llm':'not_run','qualification':'actual_trained_classical_baselines_only'}


def native(d,dataset,bundle,expected,tier):
    # This is intentionally not a generated-code executor. Exact answers only.
    manifest,fingerprint=w.verified_model_bundle(bundle,expected)
    tools=w.archive_import('intelligence').LocalTools(manifest)
    reports=[]
    for task in sorted({x['task'] for x in d['generation']}):
        cases=[x for x in d['generation'] if x['task']==task];rows=[]
        for case in cases:
            start=time.perf_counter();answer=tools.generate(case['prompt'],tier,max_tokens=64);seconds=time.perf_counter()-start
            rows.append({'id':case['id'],'score':float(answer.strip().casefold()==case['expected'].strip().casefold()),'seconds':seconds,'response_sha256':hashlib.sha256(answer.encode()).hexdigest()})
        reports.append(report(dataset,w.canonical_hash(cases),task,'archive_llama_cli:'+tier,rows,model_sha256=fingerprint))
    return {'basis':d['basis'],'reports':reports,'qualification':'bounded_exact_answer_native_probe_not_general_coding_or_reasoning_acceptance'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dataset',default=ROOT/'fixtures/model-evaluation.json');p.add_argument('--bundle');p.add_argument('--expect-manifest');p.add_argument('--tier',choices=('scout','general','deep'),default='scout');p.add_argument('--allow-non-sensitive-prompts',action='store_true');a=p.parse_args()
    if not w.verify()['ok']:raise ValueError('suite_integrity_failed')
    d,sha=load(a.dataset)
    if a.bundle:
        if not a.expect_manifest or not a.allow_non_sensitive_prompts:raise ValueError('reviewed_bundle_and_non_sensitive_prompt_ack_required')
        result=native(d,sha,a.bundle,a.expect_manifest,a.tier)
    else:result=classical(d,sha)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__':main()
