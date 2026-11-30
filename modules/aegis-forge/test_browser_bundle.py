"""Portable bundle acceptance using tiny synthetic inputs."""

import io
import json
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
import zipfile

import browser_bundle as bundle


def x64_fixture():
    header = bytearray(64)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 64)
    return bytes(header) + b"PE\0\0\x64\x86"


class BrowserBundleTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.downloads = self.root / "downloads"
        self.downloads.mkdir()
        self.destination = self.root / "portable folder"
        components = {role: f"runtime/{role}/{role}.exe" for role in bundle.EXECUTABLES}
        with zipfile.ZipFile(self.downloads / "runtime.zip", "w") as archive:
            for path in components.values():
                archive.writestr(path.removeprefix("runtime/"), x64_fixture())
        with tarfile.open(self.downloads / "package.tgz", "w:gz") as archive:
            for name in ("cli.js", "package.json", "browsers.json"):
                content = b"fixture"
                member = tarfile.TarInfo(f"package/{name}")
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
        (self.downloads / "model.gguf").write_bytes(b"GGUFfixture")
        components.update({
            "playwright-mcp": "runtime/mcp/cli.js",
            "playwright": "runtime/mcp/package.json",
            "playwright-core": "runtime/mcp/browsers.json",
            "profile": "browser-local.opencode.json",
            "model": "models/model.gguf",
            "model-template": "models/smollm3-tools.jinja",
        })
        archives = {}
        for name, filename, kind, target in (
                ("runtime", "runtime.zip", "zip", "runtime"),
                ("mcp", "package.tgz", "npm", "runtime/mcp"),
                ("model", "model.gguf", "file", "models/model.gguf")):
            archives[name] = {"filename": filename, "format": kind, "destination": target,
                              **bundle.file_record(self.downloads / filename)}
        self.inputs = self.root / "inputs.json"
        self.inputs.write_text(
            json.dumps({"browser_name": "firefox", "artifacts": archives, "components": components}),
            encoding="utf-8")

    def test_checks_relocated_files_and_reports_missing_or_altered_components(self):
        report = bundle.prepare_bundle(self.downloads, self.destination, self.inputs)
        self.assertTrue(report["ok"])
        self.assertEqual(report["browser"], "firefox")
        self.assertFalse(report["native_execution_verified"])
        profile = bundle.read_json(self.destination / report["components"]["profile"])
        command = profile["mcp"]["servers"]["playwright"]["command"]
        self.assertEqual(command[-2:], ["--browser", "firefox"])
        self.assertEqual(command[command.index("--executable-path") + 1], "/prepared/browser.exe")
        inventory_hash = report["manifest_sha256"]
        target = self.destination.rename(self.root / "relocated bundle")
        self.assertTrue(bundle.verify(target, inventory_hash)["ok"])
        model = target / report["components"]["model"]
        model.write_bytes(b"GGUFchanged")
        (target / report["components"]["browser"]).unlink()
        (target / report["components"]["model-template"]).unlink()
        issues = bundle.verify(target, inventory_hash)["issues"]
        self.assertIn({"path": report["components"]["model"], "reason": "file bytes differ"}, issues)
        self.assertIn({"path": report["components"]["browser"], "reason": "missing file"}, issues)
        self.assertIn({"path": report["components"]["model-template"], "reason": "missing file"}, issues)
        self.assertFalse(bundle.verify(target, "0" * 64)["ok"])

    def test_hash_failure_cannot_create_or_replace_a_bundle(self):
        asset = self.downloads / "model.gguf"
        original = asset.read_bytes()
        asset.write_bytes(b"GGUFinvalid")
        with self.assertRaisesRegex(ValueError, "input SHA-256 mismatch"):
            bundle.prepare_bundle(self.downloads, self.destination, self.inputs)
        self.assertFalse(self.destination.exists())
        asset.write_bytes(original)
        report = bundle.prepare_bundle(self.downloads, self.destination, self.inputs)
        with self.assertRaises(FileExistsError):
            bundle.prepare_bundle(self.downloads, self.destination, self.inputs)
        self.assertTrue(bundle.verify(self.destination, report["manifest_sha256"])["ok"])

    def test_npm_archive_refuses_linked_members(self):
        archive = self.root / "unsafe.tgz"
        with tarfile.open(archive, "w:gz") as source:
            member = tarfile.TarInfo("package/linked")
            member.type = tarfile.SYMTYPE
            member.linkname = "../outside"
            source.addfile(member)
        with self.assertRaisesRegex(ValueError, "unsafe npm archive member"):
            bundle.unpack_npm(archive, self.destination)
