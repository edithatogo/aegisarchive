"""Synthetic beta acceptance through the actual Workbench terminal interface."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
OBSERVED = "2026-01-01T00:00:00Z"
WITHDRAWN = "2026-01-03T00:00:00Z"
COLLECTION = "beta-intake"


class BetaJourneys(unittest.TestCase):
    def test_offline_intake_citations_and_reviewed_withdrawal(self):
        """A withdrawn source stops supporting current evidence without deleting originals."""
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            data = base / "private-data"
            source = base / "selected-files"
            source.mkdir()
            document = source / "fictional-note.txt"
            document.write_bytes(b"Vermilion inspection is a fictional acceptance task.\n")
            message = base / "fictional-message.eml"
            message.write_bytes(
                b"From: Fixture Sender <sender@example.invalid>\r\n"
                b"To: Fixture Receiver <receiver@example.invalid>\r\n"
                b"Subject: Tessellated followup\r\n"
                b"Message-ID: <beta-journey@example.invalid>\r\n"
                b"MIME-Version: 1.0\r\n"
                b"Content-Type: text/plain; charset=utf-8\r\n"
                b"\r\n"
                b"Fictional email for the offline acceptance journey.\r\n"
            )
            calendar = base / "calendar-page.json"
            calendar.write_bytes(
                (ROOT / "modules/aegis-knowledge/examples/calendar-page.json").read_bytes()
            )
            originals = {path: path.read_bytes() for path in (document, message, calendar)}

            def call(*args, expected=0):
                result = subprocess.run(
                    [sys.executable, "-I", "-B", str(ROOT / "workbench.py"),
                     "--data-root", str(data), *map(str, args)],
                    cwd=ROOT, capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
                return json.loads(result.stdout) if expected == 0 else result.stderr + result.stdout

            def knowledge(*args, expected=0):
                return call("run", "knowledge", "--", "--collection", COLLECTION,
                            *args, expected=expected)

            def search(query):
                result = call("search", query, "--collection", COLLECTION)
                self.assertEqual([scope["scope"] for scope in result["scopes"]],
                                 ["knowledge:" + COLLECTION])
                self.assertFalse(result["external_effects"])
                return result["scopes"][0]["hits"]

            self.assertTrue(knowledge("scan", source, "--observed-at", OBSERVED)["complete"])
            self.assertEqual(knowledge("import-eml", message, "--source",
                                       "synthetic:beta-mail", "--observed-at", OBSERVED)["records"], 1)
            self.assertEqual(knowledge("import-graph-page", calendar)["records"], 2)

            doc_hit, = search("vermilion")
            mail_hit, = search("tessellated")
            self.assertEqual(doc_hit["uri"], document.as_uri())
            self.assertEqual(mail_hit["uri"], message.as_uri())
            calendar_hits = search("Draft review")
            draft = next(hit for hit in calendar_hits if hit["title"] == "Draft review")
            for hit in (doc_hit, mail_hit, draft):
                self.assertRegex(hit["id"], r"^[0-9a-f]{64}$")
                self.assertRegex(hit["revision"], r"^[0-9a-f]{64}$")
            proposals = knowledge("propose")
            self.assertEqual(proposals["applied"], 0)
            self.assertTrue(any(item["kind"] == "calendar_conflict"
                                for item in proposals["proposals"]))

            graph = call("graph", "--collection", COLLECTION)
            by_uri = {node["uri"]: node for node in graph["nodes"]}
            self.assertEqual(by_uri[doc_hit["uri"]]["type"], "document")
            self.assertEqual(by_uri[mail_hit["uri"]]["type"], "correspondence")
            self.assertEqual(by_uri[draft["uri"]]["type"], "meeting")
            for hit in (doc_hit, mail_hit, draft):
                self.assertEqual(by_uri[hit["uri"]]["revision"], hit["revision"])

            def endpoint(hit):
                node = by_uri[hit["uri"]]
                return {key: node[key] for key in ("id", "revision")}

            # This is an explicit, fictional reviewed link, not a model inference.
            links = base / "reviewed-links.json"
            links.write_text(json.dumps({"schema_version": 1, "links": [{
                "source": endpoint(doc_hit), "target": endpoint(mail_hit),
                "relation": "references", "evidence": endpoint(doc_hit),
            }]}), encoding="utf-8")
            digest = hashlib.sha256(links.read_bytes()).hexdigest()
            linked = call("graph", "--collection", COLLECTION,
                          "--links", links, "--expect-links", digest)
            self.assertTrue(any(
                edge["basis"] == "explicit_reviewed_manifest"
                and edge["evidence"] == endpoint(doc_hit)["id"]
                and edge["target"] == endpoint(mail_hit)["id"]
                for edge in linked["links"]
            ))

            # A wrong revision must not remove the selected source.
            stale = "0" * 64 if doc_hit["revision"] != "0" * 64 else "1" * 64
            error = knowledge("withdraw", doc_hit["id"], "--expect-revision", stale,
                              "--observed-at", WITHDRAWN, expected=2)
            self.assertIn("withdrawal_revision_conflict", error)
            self.assertEqual(search("vermilion")[0]["revision"], doc_hit["revision"])

            receipt = knowledge("withdraw", doc_hit["id"], "--expect-revision",
                                doc_hit["revision"], "--observed-at", WITHDRAWN)
            self.assertTrue(receipt["historical_bytes_retained"])
            self.assertEqual(receipt["withdrawn_record_id"], doc_hit["id"])
            self.assertEqual(receipt["tombstones"], 1)
            self.assertFalse(receipt["checkpoint_advanced"])
            self.assertFalse(receipt["external_effects"])
            self.assertEqual(search("vermilion"), [])

            after = call("graph", "--collection", COLLECTION)
            self.assertNotIn(doc_hit["uri"], {node["uri"] for node in after["nodes"]})
            self.assertIn("reviewed_link_endpoint_not_current", call(
                "graph", "--collection", COLLECTION, "--links", links,
                "--expect-links", digest, expected=2))
            self.assertEqual(search("tessellated")[0]["revision"], mail_hit["revision"])
            self.assertIn(draft["revision"], {hit["revision"] for hit in search("Draft review")})
            self.assertEqual({path: path.read_bytes() for path in originals}, originals)


if __name__ == "__main__":
    unittest.main()
