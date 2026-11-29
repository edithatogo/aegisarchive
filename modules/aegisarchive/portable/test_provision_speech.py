"""Regression coverage for complete speech staging with generated launchers."""
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from portable import provision_speech as speech


class SpeechProvisioningTests(unittest.TestCase):
    def test_generated_wrapper_seeds_runtime_before_loading_voice(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            site = root / 'piper-site'
            site.mkdir()
            (root / 'onnx-runtime' / 'Library' / 'bin').mkdir(parents=True)
            (site / 'onnxruntime.py').write_text(
                'seed = None\ndef set_seed(value):\n    global seed\n    seed = value\n')
            (site / 'piper.py').write_text(
                'import onnxruntime\nclass PiperVoice:\n'
                '    @staticmethod\n    def load(*args, **kwargs):\n'
                '        assert onnxruntime.seed == 42\n        return PiperVoice()\n'
                '    def synthesize_wav(self, text, output):\n'
                '        output.setparams((1, 2, 16000, 0, "NONE", "PCM"))\n'
                '        output.writeframes(b"\\0" * 32)\n')
            entry = root / 'piper_entry.py'
            entry.write_text(speech.PIPER_ENTRY)
            result = subprocess.run([sys.executable, '-I', '-B', str(entry),
                '--model', 'voice', '--config', 'config', '--seed', '42',
                '--output_file', str(root / 'out.wav')], input='archive',
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertGreater((root / 'out.wav').stat().st_size, 44)

    def test_pruned_console_directories_do_not_replace_native_asset_path(self):
        """Exercise all staging steps while replacing network and build processes."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            python = root / "python"
            python.write_bytes(b"bundled interpreter")
            destination = root / "bundle"
            wheel_bytes = b"test pinned wheel"
            wheel_name = "piper_tts-1.8.0-py3-none-any.whl"
            preflights = []

            def download(url, target, expected):
                target = Path(target)
                if "whisper.cpp/tarball" in url:
                    with tarfile.open(target, "w:gz") as archive:
                        content = b"MIT licence"
                        entry = tarfile.TarInfo("source/LICENSE")
                        entry.size = len(content)
                        archive.addfile(entry, io.BytesIO(content))
                else:
                    target.write_bytes(b"pinned fixture")
                return {"url": url, "sha256": speech.digest(target)}

            def run(command, log, **kwargs):
                command = list(map(str, command))
                if "--build" in command:
                    binary = Path(command[command.index("--build") + 1]) / "bin"
                    binary.mkdir(parents=True)
                    (binary / ("whisper-cli.exe" if os.name == "nt" else "whisper-cli")).write_bytes(b"native whisper")
                elif "download" in command:
                    wheels = Path(command[command.index("--dest") + 1])
                    (wheels / wheel_name).write_bytes(wheel_bytes)
                elif "install" in command:
                    site = Path(command[command.index("--target") + 1])
                    (site / "piper").mkdir(parents=True)
                    (site / "piper" / "runtime.dat").write_bytes(b"package data retained")
                    (site / "COPYING").write_text("GPL-3.0", encoding="utf-8")
                    for name in ("bin", "Scripts"):
                        (site / name).mkdir()
                        (site / name / "piper").write_text("#!build-host-python", encoding="utf-8")
                elif "--help" in command:
                    self.assertEqual(command[1:5], ["-X", "utf8", "-I", "-B"])
                    self.assertTrue(Path(command[-2]).is_file())
                    preflights.append(command)

            wheel_pins = {"piper-tts": {"version": "1.8.0", "wheels": {
                wheel_name: hashlib.sha256(wheel_bytes).hexdigest()}}}
            with patch.object(speech, "download", side_effect=download), \
                 patch.object(speech, "run", side_effect=run), \
                 patch.object(speech.subprocess, "check_output", return_value="3.15.2\n"), \
                 patch.object(speech, "stage_onnx_runtime", autospec=True) as stage_runtime, \
                 patch.object(speech, "WHEEL_PINS", wheel_pins), \
                 patch.object(speech.platform, "platform", return_value="test native platform"):
                assets = speech.provision(destination, python)

            for key, asset in assets.items():
                path = destination / asset["path"]
                self.assertTrue(path.is_file(), key)
                self.assertEqual(asset["sha256"], speech.digest(path))
            self.assertEqual((destination / assets["whisper"]["path"]).read_bytes(), b"native whisper")
            self.assertEqual(assets["piper"]["interpreter"], "python")
            self.assertFalse((destination / "speech/piper-site/bin").exists())
            self.assertFalse((destination / "speech/piper-site/Scripts").exists())
            self.assertEqual((destination / "speech/piper-site/piper/runtime.dat").read_bytes(), b"package data retained")
            self.assertEqual((destination / "speech/PIPER-COPYING").read_text(), "GPL-3.0")
            report = json.loads((destination / "speech/provenance.json").read_text())
            self.assertEqual(report["omitted_generated_entrypoints"], ["Scripts/piper", "bin/piper"])
            self.assertEqual(len(preflights), 1)
            stage_runtime.assert_called_once()

    def test_windows_conda_payload_keeps_binding_dll_and_both_notice_locations(self):
        name = "onnxruntime-1.32.0-fixture"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def download(url, path, expected):
                with zipfile.ZipFile(path, "w") as pkg:
                    for section, files in {
                        "pkg": ["Lib/python/site-packages/onnxruntime/capi/binding.pyd",
                                "Library/bin/runtime.dll", "Library/include/dev.h", "info/licenses/runtime.txt"],
                        "info": ["info/licenses/upstream.txt"],
                    }.items():
                        raw = io.BytesIO()
                        with tarfile.open(fileobj=raw, mode="w:zst") as archive:
                            for filename in files:
                                member = tarfile.TarInfo(filename)
                                member.size = 1
                                archive.addfile(member, io.BytesIO(b"x"))
                        pkg.writestr(f"{section}-{name}.tar.zst", raw.getvalue())
                return {"url": url, "sha256": expected}
            pins = {"win-64": {name + ".conda": {"sha256": "1" * 64, "license": "MIT"}}}
            with patch.object(speech, "download", side_effect=download), patch.object(speech, "onnx_packages", return_value=pins):
                receipts = []
                speech.stage_onnx_runtime(root, root / "speech", "win-64", receipts)
            staged = root / "speech/onnx-runtime"
            self.assertTrue((staged / "Lib/python/site-packages/onnxruntime/capi/binding.pyd").is_file())
            self.assertTrue((staged / "Library/bin/runtime.dll").is_file())
            self.assertFalse((staged / "Library/include/dev.h").exists())
            self.assertEqual({p.name for p in (staged / "notices").rglob("*.txt")}, {"runtime.txt", "upstream.txt"})
            self.assertEqual(receipts[0]["license"], "MIT")


if __name__ == "__main__":
    unittest.main()
