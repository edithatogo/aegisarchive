"""Independent synthetic expectations, real CLI and negative trust boundaries."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import motion


class MotionEndToEnd(unittest.TestCase):
    def test_cli_interval_conservation_corrections_and_exchange(self):
        with tempfile.TemporaryDirectory() as temp:
            command = [sys.executable, str(ROOT / "motion.py"), "analyse", str(ROOT / "fixtures/synthetic.json"), "--data-root", temp, "--run-id", "synthetic"]
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            output = Path(temp) / "motion/synthetic"
            receipt = json.loads(run.stdout)
            for name, expected in receipt["sha256"].items():
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), expected)
            report = json.loads((output / "report.json").read_text())
            first = report["tasks"][0]
            self.assertEqual({k: first[k] for k in ("elapsed_seconds", "active_seconds", "waiting_seconds", "idle_seconds", "unknown_seconds")},
                             {"elapsed_seconds": 1200, "active_seconds": 840, "waiting_seconds": 120, "idle_seconds": 0, "unknown_seconds": 240})
            self.assertEqual(report["global_active_seconds"], 900)
            self.assertEqual(report["variants"], [{"activities": ["Review request", "File result"], "cases": 1}])
            self.assertEqual(report["handoffs"][0]["to"], "bob")
            self.assertFalse(report["hypotheses"][0]["causal_proof"])
            self.assertEqual(report["corrections"][0]["before"]["until"], "2026-11-28T09:14:00Z")
            self.assertEqual(report["corrections"][0]["replacement"]["until"], "2026-11-28T09:15:00Z")
            ocel = json.loads((output / "events.ocel.json").read_text())
            self.assertEqual(len(ocel["events"]), 11)
            objects = {o["id"] for o in ocel["objects"]}
            declared = {t["name"]: {a["name"] for a in t["attributes"]} for t in ocel["eventTypes"]}
            for event in ocel["events"]:
                self.assertTrue({a["name"] for a in event["attributes"]} <= declared[event["type"]])
                self.assertTrue(event["relationships"])
                self.assertTrue({r["objectId"] for r in event["relationships"]} <= objects)
            log = ET.parse(output / "events.xes")
            self.assertEqual(len(log.findall("trace/event")), 11)
            self.assertEqual(len(log.findall("trace/event/date[@key='aegis:until']")), 6)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_negative_lifecycle_unknown_and_activitywatch(self):
        document = json.loads((ROOT / "fixtures/synthetic.json").read_text())
        for change in (lambda d: d["events"].pop(0),
                       lambda d: d["events"][0].update(at="2026-11-28T09:00:00+10:00"),
                       lambda d: d["events"][1].update(task="unstarted"),
                       lambda d: d["events"][1].update(task=None),
                       lambda d: d["events"][1].update(body="unpermitted content"),
                       lambda d: d["events"][-1].update(kind="task_resume")):
            bad = copy.deepcopy(document)
            change(bad)
            with self.assertRaises(ValueError):
                motion.analyse(motion.prepare(bad)[0])
        events, _ = motion.prepare(document)
        no_observations = [e for e in events if e["kind"] != "observation"]
        self.assertEqual(motion.analyse(no_observations)["global_active_seconds"], 0)
        paused = copy.deepcopy(document)
        base = paused["events"][-1]
        paused["events"][-1:-1] = [
            {**base, "id": "pause", "kind": "task_pause", "at": "2026-11-28T09:21:10Z"},
            {**base, "id": "resume", "kind": "task_resume", "at": "2026-11-28T09:21:50Z"}]
        paused_report = motion.analyse(motion.prepare(paused)[0])
        self.assertEqual(paused_report["tasks"][1]["paused_seconds"], 40)
        self.assertEqual(paused_report["tasks"][1]["active_seconds"], 20)
        aw = {"type": "currentwindow", "events": [{"timestamp": "2026-11-28T09:00:00+10:00", "duration": 10, "data": {"title": "DO NOT RETAIN", "app": "private-app", "url": "https://private.invalid"}}]}
        normalized = motion.activitywatch(aw, "alice", "operator-v1")
        self.assertNotIn("DO NOT RETAIN", json.dumps(normalized))
        self.assertNotIn("private-app", json.dumps(normalized))
        self.assertEqual(normalized["events"][0]["state"], "focus")
        self.assertEqual(motion.analyse(motion.prepare(normalized)[0])["tasks"], [])
        spans = [(motion.instant("2026-11-28T09:00:00Z"), motion.instant("2026-11-28T09:02:00Z"))] * 3
        self.assertEqual(motion.seconds(spans), 120)

    @unittest.skipIf(sys.platform == "win32", "synthetic POSIX executable transport test; native Windows provider remains unqualified")
    def test_configured_mailweft_transport_and_digest_gate(self):
        # This deliberately fake provider tests only transport, never native Mailweft acceptance.
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "synthetic-provider"
            executable.write_text("#!" + sys.executable + "\nimport json\nprint(json.dumps({'conversion': {'log': {}}, 'receipt': {'synthetic': True}}))\n")
            executable.chmod(0o700)
            expected = hashlib.sha256(executable.read_bytes()).hexdigest()
            result = motion.mailweft(str(executable), expected, ROOT / "fixtures/synthetic.json", ROOT / "fixtures/synthetic.json")
            self.assertTrue(result["result"]["receipt"]["synthetic"])
            with self.assertRaises(ValueError):
                motion.mailweft(str(executable), "0" * 64, "missing", "missing")
            for payload in ({"conversion": None, "receipt": {}},
                            {"conversion": {"log": {}}, "receipt": None},
                            {"conversion": {"log": None}, "receipt": {}},
                            {"conversion": [], "receipt": {}},
                            {"conversion": {"log": {}}, "receipt": []}):
                executable.write_text("#!" + sys.executable + "\nprint(" + repr(json.dumps(payload)) + ")\n")
                expected = hashlib.sha256(executable.read_bytes()).hexdigest()
                with self.assertRaises(ValueError):
                    motion.mailweft(str(executable), expected, "synthetic.eml", "synthetic-envelope.json")


if __name__ == "__main__":
    unittest.main()
