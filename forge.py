#!/usr/bin/env python3
"""Standard-user tool preparation and explicit, reviewable command execution."""

import argparse
from contextlib import closing
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import zipfile


MANIFEST = Path(__file__).with_name("providers.json")
PLAN_FIELDS = {"schema_version", "workspace", "workspace_identity", "argv",
               "executable_sha256", "inputs", "timeout_seconds"}
MAX_FILE = 512 * 1024 * 1024


class ForgeError(ValueError):
    """An explicit refusal, never permission to weaken the host policy."""


def read_json(path):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ForgeError("duplicate_json_key")
            result[key] = value
        return result
    with Path(path).open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ForgeError("json_too_large")
    return json.loads(raw, object_pairs_hook=unique_pairs)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def file_hash(path):
    if not path.is_file() or path.stat().st_size > MAX_FILE:
        raise ForgeError("file_missing_or_too_large")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def workspace_path(value):
    path = Path(value).resolve(strict=True)
    if not path.is_dir():
        raise ForgeError("workspace_not_directory")
    return path


def workspace_identity(path):
    info = path.stat()
    return digest({"path": str(path), "device": info.st_dev, "inode": info.st_ino})


def input_hashes(workspace, names):
    if len(names) > 1000 or len(set(names)) != len(names):
        raise ForgeError("invalid_input_inventory")
    result = {}
    for name in sorted(names):
        relative = Path(name)
        if not isinstance(name, str) or relative.is_absolute() or ".." in relative.parts:
            raise ForgeError("input_outside_workspace")
        path = workspace
        for part in relative.parts:
            path = path / part
            if path.is_symlink():
                raise ForgeError("symlink_input")
        if not path.resolve(strict=True).is_relative_to(workspace):
            raise ForgeError("input_outside_workspace")
        result[name] = file_hash(path)
    return result


def executable_path(value):
    candidate = shutil.which(value)
    if candidate is None:
        raise ForgeError("executable_unavailable")
    path = Path(candidate).resolve(strict=True)
    if os.name == "nt" and path.suffix.lower() in {".cmd", ".bat"}:
        raise ForgeError("native_executable_required")
    return path


def make_plan(workspace, argv, inputs=(), timeout=120):
    workspace = workspace_path(workspace)
    if not argv or not all(isinstance(x, str) and x and "\0" not in x for x in argv):
        raise ForgeError("invalid_argv")
    if type(timeout) is not int or not 1 <= timeout <= 3600:
        raise ForgeError("invalid_timeout")
    executable = executable_path(argv[0])
    body = {"schema_version": 1, "workspace": str(workspace),
            "workspace_identity": workspace_identity(workspace),
            "argv": [str(executable), *argv[1:]],
            "executable_sha256": file_hash(executable),
            "inputs": input_hashes(workspace, inputs), "timeout_seconds": timeout}
    return {**body, "plan_id": digest(body)}


def validate_plan(plan, expected=None):
    """Validate immutable review identity without consulting mutable workspace state."""
    if not isinstance(plan, dict) or set(plan) != PLAN_FIELDS | {"plan_id"}:
        raise ForgeError("invalid_plan")
    body = {key: plan[key] for key in PLAN_FIELDS}
    if type(plan["schema_version"]) is not int or plan["schema_version"] != 1:
        raise ForgeError("unsupported_plan_schema")
    if plan["plan_id"] != digest(body) or (expected is not None and expected != plan["plan_id"]):
        raise ForgeError("plan_changed")
    if not isinstance(plan["inputs"], dict):
        raise ForgeError("invalid_inputs")


def validate_bindings(plan):
    """Require live bindings only for a dry run or a previously unattempted operation."""
    actual = make_plan(plan["workspace"], plan["argv"], list(plan["inputs"]), plan["timeout_seconds"])
    if actual != plan:
        raise ForgeError("workspace_executable_or_input_changed")
    return workspace_path(plan["workspace"])


def ledger_path(data_root):
    root = Path(data_root or os.environ.get("AEGIS_DATA_ROOT", Path.home() / ".aegis-workbench")).expanduser().absolute()
    ledger = root / "forge" / "operations.sqlite"
    if any(path.is_symlink() for path in (ledger, *ledger.parents)):
        raise ForgeError("symlink_ledger")
    return ledger


def validated_receipt(identifier, raw):
    try:
        receipt = json.loads(raw)
        if (not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{64}", identifier)
                or not isinstance(receipt, dict) or set(receipt) != {"plan_id", "status", "execution_attempted", "returncode"}
                or receipt["plan_id"] != identifier or type(receipt["execution_attempted"]) is not bool):
            raise ValueError("receipt_shape")
        status, attempted, code = receipt["status"], receipt["execution_attempted"], receipt["returncode"]
        valid = ((status == "succeeded" and attempted and type(code) is int and code == 0)
                 or (status == "failed" and attempted and type(code) is int and code != 0)
                 or (status in ("timed_out", "launch_failed") and attempted and code is None)
                 or (status in ("changed_before_execution", "running_or_interrupted") and not attempted and code is None))
        if not valid: raise ValueError("receipt_state")
    except (ValueError, TypeError, KeyError):
        raise ForgeError("invalid_stored_receipt") from None
    return receipt


def selected_receipt(data_root, identifier):
    path = ledger_path(data_root)
    if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{64}", identifier):
        raise ForgeError("invalid_plan_id")
    if not path.is_file(): raise ForgeError("forge_ledger_unavailable")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        row = db.execute("SELECT receipt FROM operations WHERE id=?",(identifier,)).fetchone()
        if row is None: raise ForgeError("forge_receipt_missing")
        receipt = validated_receipt(identifier,row[0])
        return {"receipt":receipt,"receipt_sha256":hashlib.sha256(row[0].encode()).hexdigest(),
                "authentication":"local_ledger_not_signed"}


def ledger_health(data_root):
    path = ledger_path(data_root)
    if not path.exists():
        return {"ok":True,"status":"absent","receipts":0,"ambiguous":0,"invalid":0}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        db.execute("BEGIN")
        check = db.execute("PRAGMA quick_check").fetchall()
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operations'").fetchone():
            return {"ok":False,"status":"incomplete_schema"}
        count = ambiguous = invalid = 0
        for identifier,raw in db.execute("SELECT id,receipt FROM operations"):
            count += 1
            try:
                receipt = validated_receipt(identifier,raw)
                if receipt["status"] in ("running_or_interrupted","timed_out"):
                    ambiguous += 1
            except ForgeError:
                invalid += 1
        return {"ok":check == [("ok",)] and invalid == 0,"status":"inspected","receipts":count,
                "ambiguous":ambiguous,"invalid":invalid,"automatic_retry":False,
                "scope":"structural_consistency_not_external_effect_or_authenticity"}


def execute_plan(plan, *, execute=False, expected=None, interactive=False, data_root=None):
    if execute and not expected:
        raise ForgeError("reviewed_plan_id_required")
    validate_plan(plan, expected)
    if not execute:
        validate_bindings(plan)
        return {"status": "dry_run", "execution_attempted": False, "plan": plan}
    ledger = ledger_path(data_root)
    ledger.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # ponytail: one local SQLite ledger; no distributed execution or automatic retry.
    with closing(sqlite3.connect(ledger, timeout=5)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY, receipt TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT receipt FROM operations WHERE id = ?", (plan["plan_id"],)).fetchone()
        if row:
            return {**validated_receipt(plan["plan_id"],row[0]), "execution_attempted": False, "duplicate": True}
        validate_bindings(plan)
        receipt = {"plan_id": plan["plan_id"], "status": "running_or_interrupted",
                   "execution_attempted": False, "returncode": None}
        db.execute("INSERT INTO operations VALUES (?, ?)", (plan["plan_id"], json.dumps(receipt)))
        db.commit()
        try:
            workspace = validate_bindings(plan)
            result = subprocess.run(plan["argv"], cwd=workspace, shell=False,
                                    stdin=None if interactive else subprocess.DEVNULL,
                                    stdout=None if interactive else subprocess.DEVNULL,
                                    stderr=None if interactive else subprocess.DEVNULL,
                                    timeout=plan["timeout_seconds"], check=False)
            receipt.update(status="succeeded" if result.returncode == 0 else "failed",
                           execution_attempted=True, returncode=result.returncode)
        except subprocess.TimeoutExpired:
            receipt.update(status="timed_out", execution_attempted=True)
        except OSError:
            receipt.update(status="launch_failed", execution_attempted=True)
        except ForgeError:
            receipt.update(status="changed_before_execution")
        db.execute("UPDATE operations SET receipt = ? WHERE id = ?",
                   (json.dumps(receipt), plan["plan_id"]))
    return receipt


def agent_plan(workspace, executable, prompt, inputs=(), timeout=120):
    argv = [executable, "--sandbox", "workspace-write", "--ask-for-approval", "never",
            "--cd", str(workspace_path(workspace)), "exec", "--", prompt]
    return make_plan(workspace, argv, inputs, timeout)


def doctor(executable="codex"):
    packages = {}
    for name in ("playwright", "robotframework", "rpaframework-windows", "pywinauto"):
        try:
            packages[name] = {"installed": True, "version": importlib.metadata.version(name)}
        except importlib.metadata.PackageNotFoundError:
            packages[name] = {"installed": False, "version": None}
    return {"schema_version": 1, "platform": platform.system(), "machine": platform.machine(),
            "python": platform.python_version(), "agent_executable": shutil.which(executable),
            "optional_packages": packages, "sandbox": "not_probed",
            "managed_policy": "not_probed", "native_bundle_acceptance": "not_qualified",
            "package_presence_is_runtime_qualification": False}


def prepare(archive, artifact, destination, *, execute=False, manifest=MANIFEST):
    catalog = read_json(manifest)
    entry = catalog["artifacts"].get(artifact)
    if entry is None:
        raise ForgeError("unknown_artifact")
    archive = Path(archive).resolve(strict=True)
    if file_hash(archive) != entry["sha256"]:
        raise ForgeError("archive_hash_mismatch")
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise ForgeError("destination_exists")
    if destination.parent.resolve(strict=True) != destination.parent:
        raise ForgeError("noncanonical_destination_parent")
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        if len(members) > 5000 or sum(item.file_size for item in members) > 1024 * 1024 * 1024:
            raise ForgeError("archive_limits_exceeded")
        names, files = set(), set()
        for item in members:
            path = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            name = str(path).casefold()
            if (path.is_absolute() or not path.parts or ".." in path.parts
                    or "\\" in item.filename or ":" in item.filename
                    or any(part.endswith((".", " ")) or part.split(".")[0].upper() in
                           {"CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(1, 10)],
                            *[f"LPT{i}" for i in range(1, 10)]} for part in path.parts)
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or name in names or path.parts[0].casefold() == "preparation-receipt.json"):
                raise ForgeError("unsafe_archive_member")
            names.add(name)
            if not item.is_dir():
                files.add(name)
        if any(str(parent) in files for name in names for parent in PurePosixPath(name).parents):
            raise ForgeError("archive_path_collision")
        receipt = {"artifact": artifact, "sha256": entry["sha256"], "destination": str(destination),
                   "status": "verified_dry_run", "files": len(files), "executables_launched": False}
        if execute:
            destination.mkdir(mode=0o700)
            # Extraction never invokes an installer, changes PATH, or fetches dependencies.
            for item in members:
                target = destination.joinpath(*PurePosixPath(item.filename).parts)
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(item) as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output, length=1024 * 1024)
                    target.chmod(0o755 if (item.external_attr >> 16) & 0o111 else 0o644)
            receipt["status"] = "prepared_not_runtime_qualified"
            (destination / "preparation-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="Suite data root; defaults to AEGIS_DATA_ROOT or ~/.aegis-workbench")
    commands = parser.add_subparsers(dest="command", required=True)
    diagnose = commands.add_parser("doctor", aliases=["capabilities"])
    diagnose.add_argument("--executable", default="codex")
    commands.add_parser("health")
    receipt = commands.add_parser("receipt"); receipt.add_argument("plan_id")
    stage = commands.add_parser("prepare")
    stage.add_argument("--archive", required=True)
    stage.add_argument("--artifact", required=True)
    stage.add_argument("--destination", required=True)
    stage.add_argument("--execute", action="store_true")
    plan = commands.add_parser("plan")
    agent = commands.add_parser("agent")
    for item in (plan, agent):
        item.add_argument("--workspace", required=True)
        item.add_argument("--input", action="append", default=[])
        item.add_argument("--timeout", type=int, default=120)
        item.add_argument("--output", type=Path)
    plan.add_argument("argv", nargs=argparse.REMAINDER)
    agent.add_argument("--executable", default="codex")
    agent.add_argument("--prompt", required=True)
    agent.add_argument("--execute", action="store_true")
    agent.add_argument("--expect-plan")
    run = commands.add_parser("run")
    run.add_argument("plan", type=Path)
    run.add_argument("--execute", action="store_true")
    run.add_argument("--expect-plan")
    args = parser.parse_args(argv)
    try:
        if args.command in ("doctor", "capabilities"):
            result = doctor(args.executable)
        elif args.command == "health":
            result = ledger_health(args.data_root)
        elif args.command == "receipt":
            result = selected_receipt(args.data_root,args.plan_id)
        elif args.command == "prepare":
            result = prepare(args.archive, args.artifact, args.destination, execute=args.execute)
        elif args.command == "run":
            result = execute_plan(read_json(args.plan),
                                  execute=args.execute, expected=args.expect_plan, data_root=args.data_root)
        else:
            if args.command == "plan":
                command = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
                result = make_plan(args.workspace, command, args.input, args.timeout)
            else:
                result = agent_plan(args.workspace, args.executable, args.prompt, args.input, args.timeout)
            if args.output:
                with args.output.open("x", encoding="utf-8") as output:
                    output.write(json.dumps(result, indent=2) + "\n")
            if args.command == "agent" and args.execute:
                result = execute_plan(result, execute=True, expected=args.expect_plan,
                                      interactive=True, data_root=args.data_root)
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok") is not False and result.get("status") not in {"failed", "timed_out", "launch_failed",
                    "running_or_interrupted", "changed_before_execution"} else 2
    except ForgeError as error:
        print(json.dumps({"status": "refused", "reason": str(error), "execution_attempted": False}))
        return 2
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, zipfile.BadZipFile, RuntimeError) as error:
        # A ledger write can fail after execution. Preserve ambiguity; never suggest a retry.
        print(json.dumps({"status": "error", "reason": type(error).__name__,
                          "execution_attempted": None, "automatic_retry": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
