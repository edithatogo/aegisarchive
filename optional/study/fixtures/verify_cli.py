"""Verify the Study executable through its documented JSON CLI."""

import csv
import io
import json
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time


def verify(executable, folder):
    base = [executable, "--cli", "--data-directory", folder]

    def one(command, **fields):
        process = subprocess.run(
            [*base, "--request", json.dumps({"command": command, **fields})],
            check=False, capture_output=True, text=True, timeout=15,
        )
        message = json.loads(process.stdout)
        assert process.returncode == (0 if message["ok"] else 1), process.stderr
        return message

    assert subprocess.run([executable, "--cli", "--help"], check=True, capture_output=True).stdout
    with subprocess.Popen([*base, "--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as peer:
        request_id = 0

        def request(command, **fields):
            nonlocal request_id
            request_id += 1
            peer.stdin.write(json.dumps({"id": str(request_id), "command": command, **fields}) + "\n")
            peer.stdin.flush()
            assert select.select([peer.stdout], [], [], 18)[0], f"no reply to {command}"
            answer = json.loads(peer.stdout.readline())
            assert answer["id"] == str(request_id), answer
            return answer

        def good(command, **fields):
            answer = request(command, **fields)
            assert answer["ok"], answer
            return answer

        try:
            assert good("status")["status"]["state"] == "idle"
            assert request("pause")["error"]["code"] == "invalid_state"
            started = time.monotonic_ns()
            good("start", workflow="CSV exercise", label="Import", category="work")
            time.sleep(0.05)
            good("mark", label="Generate", category="wait")
            time.sleep(0.05)
            good("pause")
            time.sleep(0.05)
            assert request("mark", label="Ignored", category="work")["error"]["code"] == "invalid_state"
            good("resume", label="Review", category="work")
            time.sleep(0.05)
            record = good("stop")["record"]
            ended = time.monotonic_ns()
            first = record["id"]
            spans = record["intervals"]
            assert [entry["observed"]["kind"] for entry in spans] == ["work", "wait", "unobserved", "work"]
            assert spans[2]["is_gap"]
            assert all(not spans[2]["start_ms"] <= app["offset_ms"] < spans[2]["end_ms"]
                       for app in record["applications"])
            elapsed = record["checkpoint_ms"]
            assert 180 <= elapsed <= (ended - started) // 1_000_000
            assert sum(entry["end_ms"] - entry["start_ms"] for entry in spans) == elapsed

            corrected = good("edit", case_id=first, start_ms=0, label="Load CSV", category="work")["record"]
            assert corrected["intervals"][0]["observed"]["label"] == "Import"
            assert corrected["intervals"][0]["correction"]["label"] == "Load CSV"
            assert request("edit", case_id=first, start_ms=spans[2]["start_ms"],
                           label="No", category="work")["error"]["code"] == "invalid_interval"
            good("start", workflow="CSV exercise", label="Repeat", category="work")
            good("stop")
            assert len(good("cases", workflow="CSV exercise")["cases"]) == 2
            content = good("export", workflow="CSV exercise")["csv"]
            rows = list(csv.DictReader(io.StringIO(content)))
            assert len({row["case_id"] for row in rows}) == 2
            assert any(row["activity"] == "Load CSV" and row["observed_activity"] == "Import" for row in rows)
            assert any(row["source"] == "gap" for row in rows)
            output = str(Path(folder) / "activity.csv")
            good("export", workflow="CSV exercise", output=output)
            assert Path(output).read_bytes() == content.encode()
            assert not request("export", workflow="CSV exercise", output=output)["ok"]
            assert Path(output).read_bytes() == content.encode()
            assert good("clips", case_id=first)["clips"] == []
            result = request("windows", owner_bundle_id="org.aegisarchive.missing.fixture")
            assert result.get("windows") == [] or result["error"]["code"] == "screen_permission_required", result
            good("start", workflow="EOF exercise", label="Finish on EOF", category="work")
            peer.stdin.close()
            assert peer.wait(timeout=15) == 0
        finally:
            if peer.poll() is None:
                peer.terminate()
                peer.wait(timeout=15)

    assert one("case", case_id=first)["record"]["intervals"][0]["correction"]["label"] == "Load CSV"
    completed = one("cases", workflow="EOF exercise")["cases"]
    assert len(completed) == 1 and not completed[0]["recovered"]
    assert one("start", workflow="No", label="No", category="work")["error"]["code"] == "stdio_required"

    with subprocess.Popen([*base, "--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as peer:
        try:
            good("start", workflow="Large export", label="a" * 200_000, category="work")
            for index in range(3):
                good("mark", label=str(index) * 200_000, category="work")
            good("stop")
            good("start", workflow="Signal exercise", label="Finish on signal", category="work")
            peer.stdin.write(json.dumps({"command": "export", "workflow": "Large export"}) + "\n")
            peer.stdin.flush()
            assert select.select([peer.stdout], [], [], 10)[0], "no export bytes"
            peer.terminate()
            assert peer.wait(timeout=10) == 143
        finally:
            if peer.poll() is None:
                peer.kill()
                peer.wait(timeout=10)
    completed = one("cases", workflow="Signal exercise")["cases"]
    assert len(completed) == 1 and not completed[0]["recovered"]


if __name__ == "__main__":
    assert sys.version_info[:2] == (3, 15), sys.version
    with tempfile.TemporaryDirectory(prefix="aegis-study-cli-") as directory:
        verify(str(Path(sys.argv[1]).resolve()), directory)
    print("Study CLI passed timing, pause, review, repeated cases, CSV, permissions, EOF and blocked-output shutdown checks")
