#!/usr/bin/env python3
"""A small composition root for independent Aegis capabilities."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def config():
    return json.loads((ROOT / 'suite.json').read_text(encoding='utf-8'))


def git(*arguments, cwd=ROOT):
    return subprocess.run(['git', '-C', str(cwd), *arguments], check=True,
                          capture_output=True, text=True, timeout=30).stdout.strip()


def sha256(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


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


def maintain(data):
    """Read-only maintenance report; never fix policy or source data implicitly."""
    report = doctor(data)
    findings = [{'kind': 'module_integrity', 'evidence': item, 'action': 'restore_reviewed_pin'}
                for item in report['suite']['failures']]
    collection_root = data / 'knowledge'
    collections = []
    if report['suite']['ok'] and collection_root.is_dir():
        for directory in sorted(collection_root.iterdir()):
            if directory.is_symlink() or not (directory / 'state.sqlite3').is_file():
                continue
            process = subprocess.run(module_command('knowledge', data, ['--collection', directory.name, 'health']),
                                     capture_output=True, text=True, timeout=30, check=False)
            health = json.loads(process.stdout) if process.returncode == 0 else {'ok': False, 'reason': 'health_failed'}
            collections.append({'collection': directory.name, 'health': health})
            if not health.get('ok') or health.get('stale_embeddings'):
                findings.append({'kind': 'knowledge_health', 'collection': directory.name,
                                 'action': 'verify_backup_or_reimport; explicitly_rebuild_model_derivatives'})
    return {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(),
            'doctor': report, 'collections': collections, 'findings': findings,
            'autonomous_source_mutations': 0,
            'heuristics': ['rebuild_query_graph_from_current_records', 'invalidate_changed_embeddings',
                           'reject_stale_checkpoints', 'never_replay_ambiguous_effects',
                           'pin_provider_revisions', 'propose_improvements_against_holdout_evidence']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('AEGIS_DATA_ROOT', str(Path.home() / '.aegis-workbench')))
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('capabilities')
    commands.add_parser('verify')
    commands.add_parser('doctor')
    maintenance = commands.add_parser('maintain')
    maintenance.add_argument('--cloud-event', action='store_true')
    run = commands.add_parser('run'); run.add_argument('module', choices=tuple(config()['modules']))
    run.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    data = data_root(args.data_root)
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
              else doctor(data) if args.command == 'doctor' else maintain(data))
    failed = (result.get('ok') is False or result.get('suite', {}).get('ok') is False
              or result.get('doctor', {}).get('suite', {}).get('ok') is False
              or any(not item['health'].get('ok') for item in result.get('collections', [])))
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
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({'error': type(error).__name__, 'detail': str(error)[:200]}), file=sys.stderr)
        sys.exit(2)
