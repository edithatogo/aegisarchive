import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('builder',ROOT/'scripts/build_bundle.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)

class ReproducibleRelease(unittest.TestCase):
    def test_byte_identical_archives_across_relocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);one=root/'one';two=root/'relocated dir'
            for directory in (one,two):
                directory.mkdir();(directory/'entry.py').write_text('print(1)\n');(directory/'entry.py').chmod(0o755)
                (directory/'manifest.json').write_text('{}\n')
            (two/'entry.py').touch()
            a=root/'a.tar.gz';b=root/'b.tar.gz'
            builder.deterministic_archive(one,a);builder.deterministic_archive(two,b)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            with self.assertRaises(FileExistsError):builder.deterministic_archive(one,a)
