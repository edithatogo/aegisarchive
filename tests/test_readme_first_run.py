"""Exercise the published first-run example against the real local HTTP/CLI boundary."""

from datetime import datetime, timedelta
import http.client
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]


class FirstRunAcceptance(unittest.TestCase):
    def assert_graph_parity(self, actual, expected):
        for result in (actual, expected):
            self.assertIsInstance(result["observed_at"], str)
            try:
                stamp = datetime.fromisoformat(result["observed_at"])
            except ValueError:
                self.fail("Graph observation timestamp is not ISO 8601")
            self.assertIsNotNone(stamp.tzinfo)
            self.assertEqual(stamp.utcoffset(), timedelta(0))
        self.assertEqual(
            {key: value for key, value in actual.items() if key != "observed_at"},
            {key: value for key, value in expected.items() if key != "observed_at"},
        )

    def test_graph_timestamp_oracle_retains_stable_evidence_checks(self):
        actual = {"nodes": [{"id": "fictional", "revision": "r1"}],
                  "links": [], "observed_at": "2026-11-29T13:37:47.783730+00:00"}
        expected = {**actual, "observed_at": "2026-11-29T13:37:48.015489+00:00"}
        with self.assertRaises(AssertionError):
            self.assertEqual(actual, expected)
        self.assert_graph_parity(actual, expected)
        for changed in ({**expected, "nodes": []},
                        {**expected, "observed_at": "2026-11-29T13:37:48"},
                        {**expected, "observed_at": "not-a-date"},
                        {**expected, "observed_at": "2026-11-29T13:37:48+01:00"}):
            with self.subTest(changed=changed), self.assertRaises(AssertionError):
                self.assert_graph_parity(actual, changed)

    def test_readme_calendar_demo_and_read_only_console_parity(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory).resolve() / "demo-data"
            command = [
                sys.executable, "-I", "-B", str(ROOT / "workbench.py"),
                "--data-root", str(data),
            ]

            def terminal(*args):
                result = subprocess.run(
                    [*command, *args], cwd=ROOT, capture_output=True,
                    text=True, timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)

            terminal(
                "run", "knowledge", "--", "--collection", "demo",
                "import-graph-page", "modules/aegis-knowledge/examples/calendar-page.json",
            )
            # Use the actual documented server command and its allocated port.
            # The ephemeral token must never enter assertion output or test logs.
            started = time.monotonic()
            with tempfile.TemporaryFile() as startup_errors, subprocess.Popen(
                [*command, "serve", "--collection", "demo", "--session", "demo-work"],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=startup_errors,
                text=True,
            ) as process:
                startup = queue.Queue(maxsize=1)
                worker = threading.Thread(
                    target=lambda: startup.put(process.stdout.readline()),
                    daemon=True,
                )
                worker.start()

                def startup_diagnostic():
                    # Only fixed metadata; never include the URL, stderr or fragment.
                    return (f"platform={sys.platform} elapsed_s={time.monotonic() - started:.2f} "
                            f"exit_code={process.poll()} "
                            f"stderr_bytes={os.fstat(startup_errors.fileno()).st_size}")

                try:
                    try:
                        line = startup.get(timeout=30)
                    except queue.Empty:
                        self.fail("First-run server startup timeout; " + startup_diagnostic())
                    if not line:
                        self.fail("First-run server stdout closed before readiness; " + startup_diagnostic())
                    url = urlsplit(line.strip())
                    self.assertTrue(
                        url.scheme == "http" and url.hostname == "127.0.0.1"
                        and url.port and url.path == "/" and url.fragment,
                        "First-run server did not return the expected private URL shape",
                    )
                    host = "127.0.0.1:" + str(url.port)

                    def request(action, fields=None, *, authorized=True):
                        headers = {
                            "Content-Type": "application/json",
                            "Origin": "http://" + host,
                        }
                        if authorized:
                            headers["Authorization"] = "Bearer " + url.fragment
                        body = json.dumps({"action": action, **(fields or {})})
                        with closing_connection(host) as connection:
                            connection.request("POST", "/api", body, headers)
                            response = connection.getresponse()
                            return response.status, json.loads(response.read())

                    with closing_connection(host) as connection:
                        connection.request("GET", "/")
                        response = connection.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertIn(b"AegisWorkbench", response.read())
                    self.assertEqual(request("status", authorized=False)[0], 403)

                    def parity(action, fields=None):
                        code, actual = request(action, fields)
                        self.assertEqual(code, 200)
                        expected = terminal(
                            "console", "--collection", "demo", "--session", "demo-work",
                            "--request", json.dumps({"action": action, **(fields or {})}),
                        )
                        if action == "graph":
                            self.assert_graph_parity(actual, expected)
                        else:
                            self.assertEqual(actual, expected)
                        return actual

                    status = parity("status")
                    self.assertEqual(status["collections"], ["demo"])
                    self.assertEqual(status["session"], "demo-work")
                    self.assertFalse(status["execution_enabled"])
                    for subject in ("Draft review", "Project planning"):
                        with self.subTest(subject=subject):
                            result = parity("search", {"query": subject})
                            self.assertEqual(
                                [scope["scope"] for scope in result["scopes"]],
                                ["knowledge:demo"],
                            )
                            hits = result["scopes"][0]["hits"]
                            matching = [hit for hit in hits if hit["title"] == subject]
                            self.assertTrue(matching, "Documented fictional entry not found")
                            self.assertTrue(matching[0]["uri"] and matching[0]["revision"])
                    graph = parity("graph")
                    self.assertTrue({"Draft review", "Project planning"}.issubset(
                        {node["title"] for node in graph["nodes"]}
                    ))
                    self.assertEqual(parity("session")["revision"], "none")
                    self.assertEqual(parity("queue"), [])
                finally:
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=10)
                    worker.join(timeout=5)


def closing_connection(host):
    from contextlib import closing
    return closing(http.client.HTTPConnection(host, timeout=15))


if __name__ == "__main__":
    unittest.main()
