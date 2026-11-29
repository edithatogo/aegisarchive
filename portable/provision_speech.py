"""Provision pinned native speech into a portable bundle before network isolation.

Requires the bundled CPython 3.15.2 interpreter and a native CMake C/C++ toolchain.
Optional third-party Python packages remain isolated under speech/piper-site.
Output speech-assets.json is merged into the caller's LocalTools assets mapping.
The piper entrypoint is Python: launch it with the manifest's bundled python asset.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile

WHISPER_REVISION = "52a939a2a762224e255d366c1182b2af4dd1a032"
WHISPER_SOURCE_SHA256 = "691dfebd9965295c88d7a041d83aae4160977da489cdfc10c082eb2fd1ca8c7d"
PIPER_REVISION = "639388b6317fc4731e91d53da42aea68fd4166ff"
PIPER_SOURCE_SHA256 = "ffdd256e955e9606fbc8bff36a8830d259c69960958c46178a1ecc10a5901370"
VOICE_REVISION = "1162a9173d0ce503555aed757976b7a9912eae4c"
VOICE_FILES = {
    "en_US-ljspeech-medium.onnx": "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
    "en_US-ljspeech-medium.onnx.json": "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
    "MODEL_CARD": "fbee1529c89d36b3fe76d7e9f3f832dce17f44900a52d76a9bda735654766b4d",
}
WHEEL_PINS = {'piper-tts': {'version': '1.8.0',
               'wheels': {'piper_tts-1.8.0-cp39-abi3-macosx_11_0_arm64.whl': '33e7425933e9290fe651ae127916ed1ca6104cfa3d94e9049295dd3a5c449382',
                          'piper_tts-1.8.0-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.manylinux_2_28_x86_64.whl': '25b4d3f31ff70c8fa7151908e00aaa5650cbdf16bca8fcf21299f3941b89a7d3',
                          'piper_tts-1.8.0-cp39-abi3-win_amd64.whl': '5da9bfdb05dfe15da3536859d422e605483ffa6d2b3ec2c5b9593bae6b5aa6a4'}},
 'flatbuffers': {'version': '25.12.19',
                 'wheels': {'flatbuffers-25.12.19-py2.py3-none-any.whl': '7634f50c427838bb021c2d66a3d1168e9d199b0607e6329399f04846d42e20b4'}},
 'numpy': {'version': '2.5.5',
           'wheels': {'numpy-2.5.5-cp315-cp315-macosx_11_0_arm64.whl': 'd7d9be35d50366fe5ac28188364154c9e1e22ad1b977a06c9465c0680c8eeefe',
                      'numpy-2.5.5-cp315-cp315-macosx_14_0_arm64.whl': 'd0c7c0dfabdcb7cde080b7c9ef301c7533e90110198b39965141a903c7dddcf8',
                      'numpy-2.5.5-cp315-cp315-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl': '9c3e1ac3cd5d3329f4d38709ff4c21f0621bbe8779c094d6de8ec8347246fcdc',
                      'numpy-2.5.5-cp315-cp315-win_amd64.whl': 'ae9cfe4e985139c5f2db69d4310de7348bd0abc02cfdc06991c4419065f6fdca'}},
 'packaging': {'version': '26.4',
               'wheels': {'packaging-26.4-py3-none-any.whl': '81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2'}},
 'pathvalidate': {'version': '3.3.1',
                  'wheels': {'pathvalidate-3.3.1-py3-none-any.whl': '5263baab691f8e1af96092fa5137ee17df5bdfbd6cff1fcac4d6ef4bc2e1735f'}},
 'protobuf': {'version': '7.36.2',
              'wheels': {'protobuf-7.36.2-cp310-abi3-macosx_10_9_universal2.whl': 'cbc70b17ee27e28894c7fee8bb04be1abead49e936bc70eb60052531eee2079e',
                         'protobuf-7.36.2-cp310-abi3-manylinux2014_x86_64.whl': '89f23aa53c24553a2416fd4fd1ec06f74fa42b14b546d8883128813f775bbfd2',
                         'protobuf-7.36.2-cp310-abi3-win_amd64.whl': 'a300819d441e078a5608c0d3c709796bb548136058fda017ae51d425b44fd353',
                         'protobuf-7.36.2-py3-none-any.whl': 'bdb3a345d48db958e6ce1f18e508beb0cc981d64f24088427549c866cd039f1e'}}}


CONDA_CHANNEL = "https://conda.anaconda.org/conda-forge"
CONDA_PLATFORMS = {("Darwin", "arm64"): "osx-arm64", ("Linux", "x86_64"): "linux-64",
                   ("Windows", "AMD64"): "win-64"}


def onnx_packages():
    return json.loads(Path(__file__).with_name("speech-onnx-lock.json").read_text(encoding="utf-8"))


PIPER_ENTRY = '''"""Bundle-owned Piper CLI that honors the separately verified voice config."""
import argparse
import os
from pathlib import Path
import sys
import wave

sys.dont_write_bytecode = True
speech = Path(__file__).resolve().parent
native = speech / "onnx-runtime"
if os.name == "nt":
    _dll_directory = os.add_dll_directory(str(Path(sys.executable).resolve().parent))
    _onnx_dll_directory = os.add_dll_directory(str(native / "Library" / "bin"))
    bindings = native / "Lib" / "python" / "site-packages"
else:
    bindings = native / "lib" / "python3.15" / "site-packages"
sys.path[:0] = [str(bindings), str(speech / "piper-site")]
from piper import PiperVoice

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--model", required=True, type=Path)
parser.add_argument("--config", required=True, type=Path)
parser.add_argument("--output_file", required=True, type=Path)
parser.add_argument("--seed", type=int, help="Optional repeatable synthesis seed")
args = parser.parse_args()
# eSpeak accepts a short relative data path even under a long installation path.
model, config, output_file = (p.absolute() for p in (args.model, args.config, args.output_file))
os.chdir(speech)
os.environ["ESPEAK_DATA_PATH"] = "piper-site/piper"
sys.stdin.reconfigure(encoding="utf-8")
text = sys.stdin.read()
if not text.strip():
    parser.error("Speech text must not be empty")
if args.seed is not None:
    import onnxruntime
    onnxruntime.set_seed(args.seed)
voice = PiperVoice.load(str(model), config_path=str(config), use_cuda=False)
with output_file.open("xb") as output:
    with wave.open(output, "wb") as wav_file:
        voice.synthesize_wav(text, wav_file)
'''


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def download(url, target, expected):
    request = urllib.request.Request(url, headers={"User-Agent": "AegisArchive-native-provisioner/1"})
    with urllib.request.urlopen(request, timeout=180) as source, Path(target).open("wb") as output:
        shutil.copyfileobj(source, output)
    actual = digest(target)
    if actual != expected:
        raise ValueError("Downloaded checksum mismatch: " + str(target))
    return {"url": url, "sha256": actual, "bytes": Path(target).stat().st_size}


def normalize(source, target):
    """Copy trusted build output; materialize only internal symlinks as files."""
    root = Path(source).resolve()
    for incoming in sorted(root.rglob("*")):
        if any(part == "__pycache__" or part.startswith("._") for part in incoming.relative_to(root).parts):
            continue
        resolved = incoming.resolve(strict=True)
        if not resolved.is_relative_to(root):
            raise ValueError("Dependency link escapes runtime: " + str(incoming))
        outgoing = Path(target) / incoming.relative_to(root)
        if resolved.is_dir():
            if incoming.is_symlink():
                raise ValueError("Dependency directory symlink requires explicit materialization: " + str(incoming))
            outgoing.mkdir(parents=True, exist_ok=True)
        elif resolved.is_file():
            outgoing.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(resolved, outgoing)
            outgoing.chmod(0o755 if resolved.stat().st_mode & 0o111 else 0o644)
        else:
            raise ValueError("Non-regular dependency: " + str(incoming))


def stage_onnx_runtime(work, speech, target, receipts):
    """Retain the locked native libraries, Python bindings and their upstream notices."""
    prefix = work / "onnx-prefix"
    prefix.mkdir()
    site = "Lib/python/site-packages" if target == "win-64" else "lib/python3.15/site-packages"
    for filename, pin in onnx_packages()[target].items():
        name = filename.rsplit("-", 2)[0]
        path = work / filename
        receipt = download(f"{CONDA_CHANNEL}/{target}/{filename}", path, pin["sha256"])
        notices = prefix / "notices" / name
        with zipfile.ZipFile(path) as package:
            stem = filename.removesuffix(".conda")
            for section in ("info", "pkg"):
                with package.open(f"{section}-{stem}.tar.zst") as stream, tarfile.open(fileobj=stream, mode="r|zst") as archive:
                    for member in archive:
                        if member.isdir():
                            continue
                        part = PurePosixPath(member.name)
                        if member.name.startswith(("info/licenses/", "share/licenses/", "Library/share/licenses/")):
                            destination = notices
                        elif section == "pkg" and (
                            (name == "onnxruntime" and part.is_relative_to(site))
                            or (part.parent == PurePosixPath("lib") and (".so" in part.suffixes or part.suffix == ".dylib"))
                            or (part.parent == PurePosixPath("Library/bin") and part.suffix.lower() == ".dll")
                        ):
                            destination = prefix
                        else:
                            continue
                        if os.path.lexists(destination / part):
                            raise ValueError("Duplicate native package path: " + member.name)
                        archive.extract(member, destination, filter="data")
        if not notices.exists() or not any(p.is_file() for p in notices.rglob("*")):
            raise ValueError("Native package licence evidence missing: " + filename)
        receipts.append(dict(receipt, license=pin["license"]))
    # Some soname links refer to files in a different locked package.
    normalize(prefix, speech / "onnx-runtime")


def run(command, log, **kwargs):
    with Path(log).open("a", encoding="utf-8") as output:
        output.write(json.dumps(list(map(str, command))) + "\n")
        output.flush()
        subprocess.run(list(map(str, command)), stdout=output, stderr=subprocess.STDOUT,
                       check=True, timeout=1800, **kwargs)


def provision(destination, python, cmake="cmake", jobs=2):
    destination = Path(destination).resolve()
    python = Path(python).resolve(strict=True)
    version = subprocess.check_output([str(python), "-I", "-c", "import platform; print(platform.python_version())"], text=True).strip()
    if version != "3.15.2":
        raise ValueError("Pinned native speech packages require bundled Python 3.15.2")
    target = CONDA_PLATFORMS[(platform.system(), platform.machine())]
    speech = destination / "speech"
    if speech.exists():
        raise ValueError("Refusing to replace an existing speech runtime")
    speech.mkdir(parents=True)
    provenance = {"platform": platform.platform(), "python": str(python),
                  "whisper_revision": WHISPER_REVISION, "piper_revision": PIPER_REVISION, "voice_revision": VOICE_REVISION,
                  "licences": {"whisper": "MIT", "piper": "GPL-3.0", "voice_repository": "MIT", "voice_dataset": "public domain"},
                  "downloads": [], "validation": "provisioning only; native qualification must run separately"}
    with tempfile.TemporaryDirectory(prefix="aegis-speech-build-") as directory:
        work = Path(directory)
        archive = work / "whisper.tar.gz"
        provenance["downloads"].append(download(
            f"https://api.github.com/repos/ggml-org/whisper.cpp/tarball/{WHISPER_REVISION}", archive, WHISPER_SOURCE_SHA256))
        source_root = work / "source"
        source_root.mkdir()
        # Immutable upstream archive: reject every special member before extraction.
        with tarfile.open(archive) as source:
            for member in source:
                parts = Path(member.name).parts
                if member.name.startswith("/") or ".." in parts or not (member.isfile() or member.isdir()):
                    raise ValueError("Unsafe source archive entry: " + member.name)
            source.extractall(source_root, filter="data")
        source = next(source_root.iterdir())
        build = work / "build"
        flags = ["-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DGGML_METAL=OFF",
                 "-DGGML_NATIVE=OFF", "-DGGML_OPENMP=OFF", "-DWHISPER_BUILD_TESTS=OFF",
                 "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded"]
        if platform.system() == "Linux":
            flags.append("-DCMAKE_EXE_LINKER_FLAGS=-static-libgcc -static-libstdc++")
        run([cmake, "-S", source, "-B", build, *flags], speech / "build.log")
        run([cmake, "--build", build, "--config", "Release", "--target", "whisper-cli", "-j", str(jobs)], speech / "build.log")
        name = "whisper-cli.exe" if os.name == "nt" else "whisper-cli"
        candidates = list((build / "bin").rglob(name))
        if len(candidates) != 1:
            raise ValueError("Expected one whisper binary: " + repr(candidates))
        shutil.copyfile(candidates[0], speech / name)
        (speech / name).chmod(0o755)
        shutil.copyfile(source / "LICENSE", speech / "WHISPER-LICENSE")
        # Retain exact source for reproducibility; no compiler is required at runtime.
        shutil.copyfile(archive, speech / "whisper-source.tar.gz")
        stage_onnx_runtime(work, speech, target, provenance["downloads"])
        wheels = work / "wheels"
        wheels.mkdir()
        requirements = [f"{name}=={record['version']}" for name, record in WHEEL_PINS.items()]
        run([python, "-I", "-m", "pip", "download", "--disable-pip-version-check", "--only-binary=:all:",
             "--no-deps", "--dest", wheels, *requirements], speech / "pip.log")
        allowed = {filename: checksum for record in WHEEL_PINS.values() for filename, checksum in record["wheels"].items()}
        wheel_paths = sorted(wheels.glob("*.whl"))
        if len(wheel_paths) != len(WHEEL_PINS):
            raise ValueError("Missing native wheels")
        for wheel in wheel_paths:
            expected = allowed.get(wheel.name)
            if expected is None or digest(wheel) != expected:
                raise ValueError("Wheel absent from pinned hash matrix or checksum mismatch: " + wheel.name)
            provenance["downloads"].append({"filename": wheel.name, "sha256": expected,
                                           "source": "https://pypi.org", "bytes": wheel.stat().st_size})
        site = work / "site"
        run([python, "-I", "-m", "pip", "install", "--disable-pip-version-check", "--no-deps", "--no-index",
             "--no-compile", "--target", site, *wheel_paths], speech / "pip.log")
        # pip generates host-prefix console scripts; only our bundled entry is supported.
        omitted = []
        for generated_directory in ("bin", "Scripts"):
            generated = site / generated_directory
            if generated.is_dir():
                omitted.extend(path.relative_to(site).as_posix() for path in generated.rglob("*") if path.is_file())
                shutil.rmtree(generated)
        provenance["omitted_generated_entrypoints"] = sorted(omitted)
        normalize(site, speech / "piper-site")
        # Wheel bundles package and dependency licence files; expose Piper grant.
        copying = site / "COPYING"
        if not copying.exists():
            candidates = list(site.rglob("COPYING"))
            if not candidates:
                raise ValueError("Piper COPYING missing from wheels")
            copying = candidates[0]
        shutil.copyfile(copying, speech / "PIPER-COPYING")
        entry = speech / "piper_entry.py"
        entry.write_text(PIPER_ENTRY, encoding="utf-8")
        run([python, "-X", "utf8", "-I", "-B", entry, "--help"], speech / "pip.log")
        for filename, expected in VOICE_FILES.items():
            url = f"https://huggingface.co/rhasspy/piper-voices/resolve/{VOICE_REVISION}/en/en_US/ljspeech/medium/{filename}"
            provenance["downloads"].append(download(url, speech / filename, expected))
    provenance["downloads"].append(download(
        f"https://api.github.com/repos/OHF-Voice/piper1-gpl/tarball/{PIPER_REVISION}",
        speech / "piper-source.tar.gz", PIPER_SOURCE_SHA256))
    paths = {"whisper": speech / name, "piper": entry,
             "piper_model": speech / "en_US-ljspeech-medium.onnx",
             "piper_config": speech / "en_US-ljspeech-medium.onnx.json"}
    assets = {key: {"path": value.relative_to(destination).as_posix(), "sha256": digest(value)} for key, value in paths.items()}
    assets["piper"]["interpreter"] = "python"
    (destination / "speech-assets.json").write_text(json.dumps(assets, indent=2) + "\n", encoding="utf-8")
    (speech / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"speech": str(speech), "assets": str(destination / "speech-assets.json")}))
    return assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--python", required=True, type=Path)
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 64:
        parser.error("--jobs must be between 1 and 64")
    provision(args.destination, args.python, args.cmake, args.jobs)


if __name__ == "__main__":
    main()
