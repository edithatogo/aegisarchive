#!/usr/bin/env python3
"""Export the pinned superproject without needing Git at target runtime."""
import argparse
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('workbench', ROOT / 'workbench.py')
workbench = importlib.util.module_from_spec(spec); spec.loader.exec_module(workbench)


def export(repository, destination):
    archive = subprocess.run(['git', '-C', str(repository), 'archive', 'HEAD'],
                             capture_output=True, check=True, timeout=120).stdout
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        for member in tree.getmembers():
            # Export only regular tracked source; do not materialize symbolic links.
            path = destination / member.name
            if not path.resolve().is_relative_to(destination.resolve()) or not (member.isdir() or member.isfile()):
                raise ValueError('unsupported_export_member')
            if member.isdir(): path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(tree.extractfile(member).read())
                path.chmod(member.mode & 0o777)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args()
    destination = args.destination.absolute()
    if destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(ROOT):
        raise ValueError('choose_new_destination_outside_source')
    verification = workbench.verify()
    if not verification['ok'] or workbench.git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('source_must_match_clean_committed_pins')
    export(ROOT, destination)
    for module in workbench.config()['modules'].values():
        export(ROOT / module['path'], destination / module['path'])
    manifest = {'schema_version': 1, 'revisions': {'workbench': workbench.git('rev-parse', 'HEAD'), **verification['revisions']},
                'runtime_included': False, 'files': {}}
    for path in sorted(destination.rglob('*')):
        if path.is_file():
            manifest['files'][path.relative_to(destination).as_posix()] = {'sha256': workbench.sha256(path), 'bytes': path.stat().st_size}
    (destination / 'release-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'destination': str(destination), 'files': len(manifest['files']), 'runtime_included': False}))


if __name__ == '__main__': main()
