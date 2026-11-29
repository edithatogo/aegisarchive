"""Small, fixed synthetic holdout; no model assets or personal corpus required."""
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import knowledge as k

# Relevance labels are written against the fictional task, not search results.
ROWS = [
    ('pump','Pump service request','bearing vibration requires inspection','pump-case'),
    ('report','Maintenance report','technician recorded worn bearing','pump-case'),
    ('invoice','Invoice','invoice number and payment','pump-case'),
    ('permit','Permit','confined space entry authorisation','safety-case'),
    ('training','Training attendance','confined space induction complete','safety-case'),
    ('parking','Parking notice','vehicle permit available','parking-case'),
    ('calendar','Meeting notice','quarterly budget review on Thursday','finance-case'),
    ('budget','Finance approval','capital allocation authorised','finance-case'),
    ('recipe','Recipe','lentil soup and cumin','food-case'),
    ('garden','Garden note','pump watering schedule for vegetables','garden-case'),
    ('travel','Travel plan','train departs from central station','travel-case'),
    ('book','Book list','historical fiction and poetry','reading-case'),
]
CASES = [
    ('direct','lentil soup',['recipe']),
    ('linked-evidence','bearing vibration',['pump','report']),
    ('ambiguous-term','confined space permit',['permit','training']),
    ('calendar-context','quarterly budget review',['calendar','budget']),
    ('unanswerable','quantum superconductivity',[]),
    ('irrelevant-match','parking fine',[]),
    ('travel','train departs',['travel']),
]

def main():
    records = [{'id':i,'kind':'note','uri':'urn:synthetic:'+i,'title':title,'text':body,
                'edges':[{'source':i,'relation':'related','target':group}]} for i,title,body,group in ROWS]
    refs = {r['id']:{'id':k.digest(['holdout',r['id']]),'revision':k.digest(r)} for r in records}
    labels = {'schema_version':1,'cases':[{'id':i,'query':q,'expected':[refs[n] for n in relevant]} for i,q,relevant in CASES]}
    with tempfile.TemporaryDirectory() as temp:
        c = k.Collection(Path(temp)/'data','holdout',ROOT.parent/'aegisarchive')
        try:
            c.ingest(k.new_batch(c,'holdout',records,'2026-11-28T01:00:00Z'))
            print(json.dumps({'dataset':'fictional-fixed-holdout-v1','record_count':len(records),
                              'reports':[c.evaluate(labels,limit=limit) for limit in (1,3,10)]},indent=2))
        finally:
            c.close()

if __name__=='__main__': main()
