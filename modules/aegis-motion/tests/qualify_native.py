"""Opt-in actual native known-answer checks on an approved isolated host.

Use explicitly built, trusted executables and verified binary SHA256s. This
checks behavior, not build provenance, resource confinement or production use.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion


def require(condition, message):
    if not condition:
        raise ValueError(message)


def counts_without_zero(result):
    return {k:{name:n for name,n in rows.items() if n} for k,rows in result['result'].items()}


def qualify(mailweft, mail_hash, rust4pm, rust_hash):
    with tempfile.TemporaryDirectory(prefix='aegis-native-qualification-') as directory:
        root = Path(directory)
        raw = root/'fixture.eml'
        raw.write_bytes(b'From: a@example.invalid\r\nTo: b@example.invalid\r\nSubject: Example\r\n\r\nSynthetic\r\n')
        selected = {'schema_version':'1.0.0','source_id':'fixture/copy','source_sha256':motion.digest(raw.read_bytes()),
                    'byte_length':raw.stat().st_size,'observed_at':'2026-11-28T01:00:00Z','fidelity':'raw_rfc5322',
                    'coverage_claim':'unknown','producer':{'name':'synthetic','version':'1'},
                    'rights_ref':'synthetic-original','scope_ref':'synthetic-only','custodian_ref':None,
                    'locator_ref':None,'transformation_refs':[]}
        envelope=root/'source-envelope.json'; envelope.write_text(json.dumps(selected))
        converted=motion.mailweft(mailweft,mail_hash,raw,envelope)
        log=converted['result']['conversion']['log']
        observed=log['events'][0]
        require(len(log['events'])==1 and observed['type']=='source_copy_observed','mailweft_observation_known_answer_failed')
        require({(r['qualifier'],r['objectId']) for r in observed['relationships']} >= {
            ('message',converted['result']['receipt']['message_candidate_id']),
            ('source_copy',converted['result']['receipt']['source_copy_id'])}, 'mailweft_known_answer_links_failed')
        for role in ('from','to'):
            require(sum(r['qualifier']==role for r in observed['relationships'])==1,'mailweft_role_known_answer_failed')
        require(converted==motion.mailweft(mailweft,mail_hash,raw,envelope),'mailweft_nondeterministic_replay')
        source=root/'mail.ocel.json'; source.write_bytes(motion.encoded(log))
        mail_stats=motion.rust4pm_stats(rust4pm,rust_hash,source)
        require(counts_without_zero(mail_stats)=={'event_type_counts':{'source_copy_observed':1},
                  'object_type_counts':{'email_address':2,'email_message':1,'source_copy':1}},'mailweft_rust4pm_known_answer_failed')
        document,_=motion.read_json(ROOT/'fixtures/synthetic.json')
        events,_=motion.prepare(document)
        native_log,_=motion.exports(events)
        source=root/'motion.ocel.json'; source.write_bytes(motion.encoded(native_log))
        motion_stats=motion.rust4pm_stats(rust4pm,rust_hash,source)
        require(counts_without_zero(motion_stats)=={'event_type_counts':{'task_start':2,'observation':6,'handoff':1,'task_complete':2},
                   'object_type_counts':{'case':1,'task':2,'actor':2}},'motion_rust4pm_known_answer_failed')
        # Negative control on the provider's own interface, not just the Python guard.
        raw.write_bytes(raw.read_bytes()+b'changed')
        negative = motion.subprocess.run([str(motion.trusted_executable(mailweft,mail_hash)),
                'convert-evidence',str(raw),str(envelope)], capture_output=True, timeout=30, check=False)
        require(negative.returncode != 0 and b'SOURCE_LENGTH_MISMATCH' in negative.stderr and not negative.stdout,
                'native_mailweft_changed_bytes_rejection_not_established')
        return {'scope':'synthetic_native_behavior_only; executable_origin_caller_asserted',
                'mailweft_sha256':mail_hash,'rust4pm_sha256':rust_hash,
                'mailweft_receipt_sha256':motion.digest(motion.encoded(converted['result']['receipt'])),
                'mail_ocel':mail_stats,'motion_ocel':motion_stats,'changed_bytes_rejected':True,'deterministic_replay':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('mailweft','mail-hash','rust4pm','rust-hash'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    try:
        print(json.dumps(qualify(args.mailweft,args.mail_hash,args.rust4pm,args.rust_hash),indent=2))
    except (ValueError, OSError, TypeError, KeyError, motion.subprocess.SubprocessError):
        print(json.dumps({'status':'not_qualified','reason':'native_known_answer_or_provider_unavailable'}),file=sys.stderr)
        return 2
    return 0

if __name__=='__main__': sys.exit(main())
