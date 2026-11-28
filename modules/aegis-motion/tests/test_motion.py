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
        afk = {"timestamp": "2026-11-28T09:00:00Z", "duration": 10, "data": {"status": "not-afk"}}
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "activitywatch.json"
            data_root = Path(temp) / "output"
            for event in ({**afk, "data": None}, {**afk, "timestamp": 1}, None):
                with self.subTest(activitywatch_event=event):
                    source.write_text(json.dumps({"type": "afkstatus", "events": [event]}))
                    run = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "motion.py"),
                                          "import-activitywatch", str(source), "--provider-version", "v1",
                                          "--data-root", str(data_root)], capture_output=True, text=True)
                    self.assertEqual(run.returncode, 2, run.stderr)
                    error = json.loads(run.stderr)
                    self.assertEqual((error["status"], error["error"]), ("error", "ValueError"))
                    self.assertEqual(run.stdout, "")
                    self.assertFalse(data_root.exists())
        spans = [(motion.instant("2026-11-28T09:00:00Z"), motion.instant("2026-11-28T09:02:00Z"))] * 3
        self.assertEqual(motion.seconds(spans), 120)

    def test_explicit_snapshot_preserves_open_tasks_and_excludes_partial_variants(self):
        document = json.loads((ROOT / "fixtures/synthetic.json").read_text())
        # The first case has one completed activity and another still open.
        document["events"].pop()
        document["snapshot_at"] = "2026-11-28T09:23:00Z"
        base = document["events"][-2]
        document["events"].extend([
            {**base, "id": "other-start", "task": "other", "case": "other-case", "at": "2026-11-28T09:22:00Z"},
            {**base, "id": "other-pause", "kind": "task_pause", "task": "other", "case": "other-case", "at": "2026-11-28T09:22:30Z"},
        ])
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "snapshot.json"
            source.write_text(json.dumps(document))
            run = subprocess.run([sys.executable, str(ROOT / "motion.py"), "analyse", str(source),
                                  "--data-root", temp, "--run-id", "snapshot"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            output = Path(temp) / "motion/snapshot"
            report = json.loads((output / "report.json").read_text())
            rows = {row["task"]: row for row in report["tasks"]}
            self.assertEqual(rows["review-1"]["status"], "complete")
            self.assertEqual(rows["file-1"]["status"], "right_censored")
            self.assertEqual(rows["file-1"]["state_at_cutoff"], "active")
            self.assertEqual(rows["file-1"]["elapsed_seconds"], 120)
            self.assertEqual(rows["file-1"]["active_seconds"], 60)
            self.assertEqual(rows["file-1"]["unknown_seconds"], 60)
            self.assertEqual(rows["other"]["state_at_cutoff"], "paused")
            self.assertEqual(rows["other"]["unknown_seconds"], 30)
            self.assertEqual(rows["other"]["paused_seconds"], 30)
            self.assertEqual(report["variants"], [])
            self.assertEqual(report["censored_cases"], ["other-case", "request-1"])
            self.assertEqual(report["snapshot_at"], document["snapshot_at"])
            saved = json.loads((output / "events.json").read_text())
            self.assertEqual(saved["snapshot_at"], document["snapshot_at"])
            self.assertEqual(len(saved["events"]), len(document["events"]))
            self.assertEqual(len(ET.parse(output / "events.xes").findall(".//string[@key='lifecycle:transition'][@value='complete']")), 1)
            self.assertEqual(sum(e["type"] == "task_complete" for e in json.loads((output / "events.ocel.json").read_text())["events"]), 1)
            self.assertEqual(motion.analyse(motion.prepare(saved)[0], saved["snapshot_at"])["tasks"], report["tasks"])
        events, _ = motion.prepare(document)
        with self.assertRaises(ValueError):
            motion.analyse(events)  # No implicit completion or clock-based horizon.
        with self.assertRaises(ValueError):
            motion.analyse(events, "2026-11-28T09:21:30Z")  # Observation extends past horizon.
        with self.assertRaises(ValueError):
            motion.analyse(events[:2], "2026-11-28T09:05:00Z")  # Start is in range, interval end is not.
        with self.assertRaises(ValueError):
            motion.prepare({**document, "snapshot_at": None})
        closed = [e for e in events if e.get("task") == "review-1"]
        self.assertEqual(motion.analyse(closed, document["snapshot_at"])["variants"],
                         [{"activities": ["Review request"], "cases": 1}])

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
