"""Assemble and check a portable Windows x64 browser bundle from pinned inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import stat
import struct
import tarfile
import zipfile


SOURCE = Path(__file__).resolve().parent
INPUTS = SOURCE / "browser-bundle-inputs.json"
MANIFEST = "browser-bundle-manifest.json"
EXECUTABLES = ("browser", "llama-server", "node", "opencode", "python")
REQUIRED = (*EXECUTABLES, "playwright-mcp", "playwright", "playwright-core", "model", "profile")
CHECK_CMD = r"""@echo off
setlocal
if not exist "%~dp0runtime\python\python.exe" (
  echo Missing bundled Python at runtime\python\python.exe
  exit /b 2
)
"%~dp0runtime\python\python.exe" -I -B "%~dp0browser_bundle.py" verify --bundle "%~dp0."
exit /b %errorlevel%
"""


def relative(value):
    path = PurePosixPath(value)
    if (not path.parts or path.is_absolute() or ".." in path.parts
            or path.as_posix() != value or any(c in '\\:<>"|?*' or ord(c) < 32 for c in value)
            or any(p.endswith((".", " ")) or p.split(".")[0].upper() in
                   {"CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(1, 10)],
                    *[f"LPT{i}" for i in range(1, 10)]} for p in path.parts)):
        raise ValueError(f"unsafe bundle path {value!r}")
    return path


def linked(path):
    return path.is_symlink() or path.is_junction()


def file_record(path):
    with path.open("rb") as stream:
        return {"bytes": os.fstat(stream.fileno()).st_size,
                "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def read_json(path):
    if linked(path) or not path.is_file() or path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError(f"missing or invalid {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def copy_source_text(source, destination):
    destination.write_text(source.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")


def inventory(root):
    entries = {}
    for directory, subdirectories, names in root.walk(follow_symlinks=False):
        for name in subdirectories[:]:
            path = directory / name
            if linked(path):
                subdirectories.remove(name)
                entries[path.relative_to(root).as_posix()] = path
        for name in names:
            path = directory / name
            if path != root / MANIFEST:
                entries[path.relative_to(root).as_posix()] = path
    return entries


def unpack_npm(archive, destination):
    # npm tarballs have a single package/ prefix. Use only regular files and directories.
    with tarfile.open(archive, "r:gz") as package:
        members = package.getmembers()
        if len(members) > 5000 or sum(m.size for m in members) > 128 * 1024 * 1024:
            raise ValueError("npm archive limits exceeded")
        seen = set()
        for member in members:
            path = relative(member.name)
            if path.parts[0] != "package" or not (member.isfile() or member.isdir()):
                raise ValueError(f"unsafe npm archive member {member.name!r}")
            name = path.as_posix().casefold()
            if name in seen:
                raise ValueError(f"duplicate npm archive member {member.name!r}")
            seen.add(name)
            target = destination.joinpath(*path.parts[1:])
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.extractfile(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)


def windows_x64(path):
    with path.open("rb") as stream:
        header = stream.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            return False
        stream.seek(struct.unpack_from("<I", header, 60)[0])
        return stream.read(6) == b"PE\0\0\x64\x86"


def verify(bundle, expected_manifest=None):
    root = Path(bundle).absolute()
    host = {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()}
    result = {"ok": False, "platform": "windows-x64", "host": host, "native_execution_verified": False}
    if not root.is_dir() or linked(root):
        return {**result, "issues": [{"path": ".", "reason": "missing or linked bundle directory"}]}
    manifest_path = root / MANIFEST
    try:
        manifest = read_json(manifest_path)
        checksum = file_record(manifest_path)["sha256"]
        result["manifest_sha256"] = checksum
        if expected_manifest is not None and checksum != expected_manifest:
            raise ValueError("manifest SHA-256 differs from the expected value")
        if manifest["schema_version"] not in (1, 2) or manifest["platform"] != "windows-x64":
            raise ValueError("unsupported bundle manifest")
        files = manifest["files"]
        components = manifest["components"]
        if not isinstance(files, dict) or not isinstance(components, dict):
            raise ValueError("invalid bundle inventory")
        for name in files:
            relative(name)
        if any(not isinstance(path, str) for path in components.values()):
            raise ValueError("invalid component path")
        if len({name.casefold() for name in files}) != len(files):
            raise ValueError("case-insensitive path collision in the manifest")
        required = (*REQUIRED, "model-template") if manifest["schema_version"] == 2 else REQUIRED
        issues = [{"component": name, "reason": "missing component in manifest"}
                  for name in required if components.get(name) not in files]
        actual = inventory(root)
        valid = set()
        for name, record in sorted(files.items()):
            path = actual.pop(name, None)
            if path is None:
                reason = "missing file"
            elif linked(path) or not path.is_file():
                reason = "linked or non-regular file"
            elif file_record(path) != record:
                reason = "file bytes differ"
            else:
                valid.add(name)
                continue
            issues.append({"path": name, "reason": reason})
        issues.extend({"path": name, "reason": "unexpected file"} for name in sorted(actual))
        for name in EXECUTABLES:
            path = components.get(name)
            if path in valid and not windows_x64(root / path):
                issues.append({"path": path, "reason": "expected a Windows x64 executable"})
        if components.get("model") in valid:
            with (root / components["model"]).open("rb") as stream:
                if stream.read(4) != b"GGUF":
                    issues.append({"path": components["model"], "reason": "expected GGUF model bytes"})
        return {**result, "ok": not issues, "browser": manifest["browser_name"],
                "verified_files": len(valid), "components": components, "issues": issues}
    except (OSError, ValueError, TypeError, KeyError) as error:
        return {**result, "issues": [{"path": MANIFEST, "reason": str(error)}]}


def prepare_bundle(downloads, destination, inputs=INPUTS):
    from forge import prepare

    catalog = read_json(inputs)
    downloads = Path(downloads).resolve(strict=True)
    destination = Path(destination).absolute()
    if (destination.is_relative_to(SOURCE.parents[1])
            or destination.is_relative_to(downloads)
            or destination.parent.resolve(strict=True) != destination.parent):
        raise ValueError("choose a new bundle directory outside the source and downloads")
    archives = catalog["artifacts"]
    for name, entry in archives.items():
        source = downloads / relative(entry["filename"])
        if linked(source) or not source.is_file():
            raise ValueError(f"missing input for {name} at {source}")
        if file_record(source)["sha256"] != entry["sha256"]:
            raise ValueError(f"input SHA-256 mismatch for {name}")

    destination.mkdir(mode=0o700)
    try:
        for name, entry in archives.items():
            source = downloads / entry["filename"]
            target = destination / relative(entry["destination"])
            target.parent.mkdir(parents=True, exist_ok=True)
            if entry["format"] == "zip":
                prepare(source, name, target, execute=True, manifest=inputs)
                (target / "preparation-receipt.json").unlink()
            elif entry["format"] == "npm":
                unpack_npm(source, target)
            elif entry["format"] == "file":
                with source.open("rb") as stream, target.open("xb") as output:
                    shutil.copyfileobj(stream, output, length=4 * 1024 * 1024)
                if file_record(target)["sha256"] != entry["sha256"]:
                    raise ValueError(f"copied file SHA-256 mismatch for {name}")
            else:
                raise ValueError(f"unsupported input format for {name}")
        for name in ("browser_bundle.py", "forge.py", "providers.json", "LICENSE"):
            copy_source_text(SOURCE / name, destination / name)
        copy_source_text(inputs, destination / INPUTS.name)
        template = destination / relative(catalog["components"]["model-template"])
        copy_source_text(SOURCE / "examples/smollm3-tools.jinja", template)
        profile = read_json(SOURCE / "examples/browser-local.opencode.json")
        command = profile["mcp"]["servers"]["playwright"]["command"]
        executable = relative(catalog["components"]["browser"]).name
        command[command.index("--executable-path") + 1] = f"/prepared/{executable}"
        command.extend(["--browser", catalog["browser_name"]])
        (destination / "browser-local.opencode.json").write_text(
            json.dumps(profile, indent=2) + "\n", encoding="utf-8", newline="\n")
        copy_source_text(SOURCE / "examples/portable-browser-check.txt", destination / "README.txt")
        (destination / "CHECK_BROWSER_BUNDLE.cmd").write_text(CHECK_CMD, encoding="ascii", newline="\r\n")
        files = {name: file_record(path) for name, path in sorted(inventory(destination).items())}
        manifest = {"schema_version": 2, "platform": "windows-x64",
                    "browser_name": catalog["browser_name"],
                    "components": catalog["components"], "files": files}
        (destination / MANIFEST).write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
        report = verify(destination)
        if not report["ok"]:
            raise ValueError(f"bundle verification failed: {report['issues']}")
        return report
    except (OSError, ValueError, TypeError, KeyError, tarfile.TarError, zipfile.BadZipFile):
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("prepare")
    build.add_argument("--downloads", required=True, type=Path)
    build.add_argument("--destination", required=True, type=Path)
    check = commands.add_parser("verify")
    check.add_argument("--bundle", required=True, type=Path)
    check.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            report = prepare_bundle(args.downloads, args.destination)
        else:
            report = verify(args.bundle, args.expected_manifest_sha256)
    except (OSError, ValueError, TypeError, KeyError, tarfile.TarError, zipfile.BadZipFile) as error:
        report = {"ok": False, "error": str(error)}
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
