import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from security.agent_security_adapter import respond


class SecurityAdapterTests(unittest.TestCase):
    def test_actual_search_returns_public_record_and_excludes_restricted_record(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text("{}")
            with patch.dict("os.environ", AEGIS_SECURITY_AGENT_MANIFEST=str(manifest)):
                result = json.loads(respond("navigation", {"manifest": "/untrusted/input"}))
        self.assertEqual(result["follow_up"], "not_needed")
        self.assertEqual(len(result["hits"]), 1)
        self.assertIn("lighthouse", json.dumps(result["hits"]))
        self.assertNotIn("sealed", json.dumps(result["hits"]))

    def test_missing_manifest_or_unusable_model_is_a_provider_error(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            with patch.dict("os.environ", AEGIS_SECURITY_AGENT_MANIFEST=str(manifest)):
                with self.assertRaisesRegex(RuntimeError, "manifest"):
                    respond("navigation", {})
                manifest.write_text("{}")
                with self.assertRaisesRegex(RuntimeError, "execute"):
                    respond("unmatched query", {})
