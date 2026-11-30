"""Synthetic local acceptance: no provider, network, or user's workspace is used."""

from copy import deepcopy
from contextlib import closing, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import forge


class ForgeAcceptance(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.workspace = self.root / "workspace with spaces"
        self.workspace.mkdir()
        self.data = self.root / "private-state"
        (self.workspace / "input.txt").write_text("reviewed input", encoding="utf-8")

    def run_plan(self, plan, **kwargs):
        return forge.execute_plan(plan, data_root=self.data, **kwargs)

    def test_review_binding_duplicate_and_failure(self):
        code = "from pathlib import Path; p=Path('count.txt'); p.write_text(str(int(p.read_text())+1) if p.exists() else '1')"
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(forge.main(["--data-root", str(self.data), "plan", "--workspace",
                str(self.workspace), "--input", "input.txt", "--", sys.executable, "-c", code]), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(self.run_plan(plan)["status"], "dry_run")
        self.assertFalse(self.data.exists())
        with self.assertRaisesRegex(forge.ForgeError, "reviewed_plan_id_required"):
            self.run_plan(plan, execute=True)
        changed = deepcopy(plan)
        changed["argv"][-1] = "raise SystemExit(0)"
        with self.assertRaisesRegex(forge.ForgeError, "plan_changed"):
            self.run_plan(changed, execute=True, expected=plan["plan_id"])
        # Even a recomputed self-digest cannot replace the independently reviewed ID.
        changed["plan_id"] = forge.digest({k: changed[k] for k in forge.PLAN_FIELDS})
        with self.assertRaisesRegex(forge.ForgeError, "plan_changed"):
            self.run_plan(changed, execute=True, expected=plan["plan_id"])
        duplicate_json = self.root / "duplicate.json"
        duplicate_json.write_text('{"argv": [], "argv": ["unexpected"]}')
        with self.assertRaisesRegex(forge.ForgeError, "duplicate_json_key"):
            forge.read_json(duplicate_json)
        source = self.workspace / "input.txt"
        source.write_text("changed input", encoding="utf-8")
        with self.assertRaisesRegex(forge.ForgeError, "input_changed"):
            self.run_plan(plan, execute=True, expected=plan["plan_id"])
        source.write_text("reviewed input", encoding="utf-8")
        self.assertEqual(self.run_plan(plan, execute=True, expected=plan["plan_id"])["status"], "succeeded")
        duplicate = self.run_plan(plan, execute=True, expected=plan["plan_id"])
        self.assertTrue(duplicate["duplicate"])
        self.assertFalse(duplicate["execution_attempted"])
        self.assertEqual((self.workspace / "count.txt").read_text(), "1")
        failure = forge.make_plan(self.workspace, [sys.executable, "-c", "raise SystemExit(7)"])
        receipt = self.run_plan(failure, execute=True, expected=failure["plan_id"])
        self.assertEqual((receipt["status"], receipt["returncode"]), ("failed", 7))
        self.assertTrue(self.run_plan(failure, execute=True, expected=failure["plan_id"])["duplicate"])

    def test_agent_arguments_and_ambiguous_execution_never_replay(self):
        plan = forge.agent_plan(self.workspace, sys.executable, "Explain the synthetic fixture", ["input.txt"])
        self.assertEqual(plan["argv"][1:5], ["--sandbox", "workspace-write", "--ask-for-approval", "never"])
        self.assertEqual(plan["argv"][-3:], ["exec", "--", "Explain the synthetic fixture"])
        with patch.object(forge.subprocess, "run", return_value=subprocess.CompletedProcess(plan["argv"], 0)) as fake:
            result = self.run_plan(plan, execute=True, expected=plan["plan_id"])
            self.assertEqual(result["status"], "succeeded")
            self.assertFalse(fake.call_args.kwargs["shell"])
            self.assertEqual(fake.call_args.kwargs["cwd"], self.workspace)
            self.assertNotIn("env", fake.call_args.kwargs)  # Preserve the host's managed configuration.
        ambiguous = forge.make_plan(self.workspace, [sys.executable, "-c", "pass"])
        with closing(sqlite3.connect(self.data / "forge" / "operations.sqlite")) as db, db:
            db.execute("INSERT INTO operations VALUES (?, ?)", (ambiguous["plan_id"], json.dumps({
                "plan_id": ambiguous["plan_id"], "status": "running_or_interrupted",
                "returncode": None, "execution_attempted": False})))
        with patch.object(forge.subprocess, "run") as fake:
            self.assertEqual(self.run_plan(ambiguous, execute=True, expected=ambiguous["plan_id"])["status"],
                             "running_or_interrupted")
            fake.assert_not_called()

    def test_interactive_run_preserves_review_and_passes_the_terminal(self):
        plan = forge.make_plan(self.workspace, [sys.executable, "-c", "pass"])
        plan_file = self.root / "plan.json"
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        argv = ["--data-root", str(self.data), "run", str(plan_file), "--interactive", "--execute"]
        result = subprocess.CompletedProcess(plan["argv"], 0)
        with patch.object(forge.subprocess, "run", return_value=result) as launch, redirect_stdout(io.StringIO()):
            self.assertEqual(forge.main(argv), 2)
            launch.assert_not_called()
            self.assertEqual(forge.main([*argv, "--expect-plan", plan["plan_id"]]), 0)
            launch.assert_called_once()
            for stream in ("stdin", "stdout", "stderr"):
                self.assertIsNone(launch.call_args.kwargs[stream])
            self.assertEqual(forge.main([*argv, "--expect-plan", plan["plan_id"]]), 0)
            launch.assert_called_once()

    def test_recorded_plan_survives_its_own_input_changes(self):
        code = "from pathlib import Path; Path('input.txt').write_text('edited'); Path('count.txt').write_text('1')"
        plan = forge.make_plan(self.workspace, [sys.executable, "-c", code], ["input.txt"])
        self.assertEqual(self.run_plan(plan, execute=True, expected=plan["plan_id"])["status"], "succeeded")
        changed = deepcopy(plan)
        changed["argv"][-1] = "raise SystemExit(0)"
        with self.assertRaisesRegex(forge.ForgeError, "plan_changed"):
            self.run_plan(changed, execute=True, expected=plan["plan_id"])
        with patch.object(forge.subprocess, "run") as fake:
            receipt = self.run_plan(plan, execute=True, expected=plan["plan_id"])
            self.assertEqual(receipt["status"], "succeeded")
            self.assertTrue(receipt["duplicate"])
            self.assertFalse(receipt["execution_attempted"])
            # A receipt remains evidence even when its original workspace no longer exists.
            self.workspace.rename(self.root / "moved-workspace")
            self.assertTrue(self.run_plan(plan, execute=True, expected=plan["plan_id"])["duplicate"])
            fake.assert_not_called()

    def test_preparation_verifies_bytes_and_rejects_unsafe_members(self):
        archive, manifest = self.root / "tool.zip", self.root / "catalog.json"

        def write_archive(name, symlink=False):
            with zipfile.ZipFile(archive, "w") as bundle:
                item = zipfile.ZipInfo(name)
                if symlink:
                    item.external_attr = 0o120777 << 16
                bundle.writestr(item, "synthetic bytes")
            manifest.write_text(json.dumps({"artifacts": {"fixture": {"sha256": forge.file_hash(archive)}}}))

        write_archive("tool.txt")
        target = self.root / "prepared"
        self.assertEqual(forge.prepare(archive, "fixture", target, manifest=manifest)["status"], "verified_dry_run")
        self.assertFalse(target.exists())
        forge.prepare(archive, "fixture", target, execute=True, manifest=manifest)
        self.assertEqual((target / "tool.txt").read_text(), "synthetic bytes")
        archive.write_bytes(b"substituted")
        with self.assertRaisesRegex(forge.ForgeError, "archive_hash_mismatch"):
            forge.prepare(archive, "fixture", self.root / "other", execute=True, manifest=manifest)
        for name, symlink in (("../escape", False), ("link", True), ("C:/escape", False),
                              ("preparation-receipt.json", False),
                              ("preparation-receipt.json/payload", False),
                              ("PREPARATION-RECEIPT.JSON/payload", False)):
            write_archive(name, symlink)
            with self.subTest(name=name), self.assertRaisesRegex(forge.ForgeError, "unsafe_archive_member"):
                forge.prepare(archive, "fixture", self.root / "other", execute=True, manifest=manifest)
        self.assertFalse((self.root / "other").exists())


if __name__ == "__main__":
    unittest.main()
