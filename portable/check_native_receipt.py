"""Fail closed unless a native qualification receipt actually passed.

Never writes status passed. A missing or unreadable receipt becomes blocked.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import platform
import sys


def evaluate(path: Path, python_version=None) -> tuple[dict, int]:
    if not path.is_file():
        report = {
            'schema_version': 1,
            'kind': 'native_qualification',
            'status': 'blocked',
            'inference_claimed': False,
            'error': 'native-qualification.json was not written; assets may be missing or provision failed',
            'checks': {},
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        return report, 1
    try:
        report = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as error:
        report = {
            'schema_version': 1,
            'kind': 'native_qualification',
            'status': 'blocked',
            'inference_claimed': False,
            'error': 'unreadable native qualification receipt: ' + str(error),
            'checks': {},
        }
        return report, 1
    if not isinstance(report, dict):
        return {'status': 'blocked', 'inference_claimed': False,
                'error': 'receipt is not a JSON object'}, 1
    if report.get('status') == 'passed':
        if python_version:
            expected = (python_version, platform.system(), platform.machine())
            actual = (report.get('python_version'), report.get('system'), report.get('machine'))
            checks = report.get('checks') or {}
            required = ('external_egress_denied', 'bundled_python', 'integrity', 'scout', 'general', 'deep',
                        'synthesis', 'transcription', 'embeddings_hybrid_graph', 'git', 'console',
                        'relocated_launcher', 'relocated_station', 'integrity_after')
            missing = [name for name in required if not isinstance(checks, dict)
                       or not isinstance(checks.get(name), dict) or checks[name].get('status') != 'passed']
            if actual != expected or missing:
                return dict(report, status='failed', inference_claimed=False,
                            error=f'Expected runtime {expected}, observed {actual}. Missing passing checks: {missing}'), 1
            # Older full receipts record each model result without a top-level inference flag.
            report.setdefault('inference_claimed', True)
        return report, 0
    report['inference_claimed'] = False
    return report, 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('--python-version', help='Require the embedded version, runner platform and all native checks')
    args = parser.parse_args(argv)
    report, code = evaluate(args.receipt, args.python_version)
    checks = report.get('checks')
    summary = {name: (item.get('status') if isinstance(item, dict) else item)
               for name, item in checks.items()} if isinstance(checks, dict) else {}
    print(json.dumps({
        'status': report.get('status'),
        'inference_claimed': report.get('inference_claimed', False),
        'checks': summary,
        'error': report.get('error'),
    }))
    if code != 0:
        print('native qualification did not pass; refusing fabricated receipts',
              file=sys.stderr)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
