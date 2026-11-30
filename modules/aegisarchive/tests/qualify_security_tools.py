"""Exercise the installed CI scanner against synthetic positive/negative controls."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=("bandit", "zizmor"))
    tool = parser.parse_args().tool
    executable = Path(sys.executable).with_name(tool)
    print(f"Qualifying {tool} {version(tool)} with {sys.version}", flush=True)
    with tempfile.TemporaryDirectory(prefix=f"{tool}-controls-") as temporary:
        root = Path(temporary)
        if tool == "bandit":
            positive = root / "positive.py"
            negative = root / "negative.py"
            positive.write_text("eval(input())\n", encoding="utf-8")
            negative.write_text('print("safe")\n', encoding="utf-8")
            args = ["-ll", "-ii", "--format", "json"]
            expected_code, key, rule = 1, "test_id", "B307"
        else:
            positive = root / "positive.yml"
            negative = root / "negative.yml"
            header = (
                "name: Scanner control\non: issues\npermissions:\n  contents: read\n"
                "jobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n"
            )
            positive.write_text(
                header + '      - run: echo "${{ github.event.issue.title }}"\n',
                encoding="utf-8",
            )
            negative.write_text(
                header + "      - run: echo safe\n", encoding="utf-8"
            )
            args = ["--offline", "--no-config", "--strict-collection",
                    "--min-severity", "medium", "--min-confidence", "medium",
                    "--format", "json-v1"]
            expected_code, key, rule = 14, "ident", "template-injection"
        for fixture, code in ((positive, expected_code), (negative, 0)):
            result = subprocess.run(
                [str(executable), *args, str(fixture)],
                cwd=root, capture_output=True, text=True, timeout=60, check=False,
            )
            if result.returncode != code:
                raise RuntimeError(
                    f"{tool} {fixture.name}: exit {result.returncode}, expected {code}\n"
                    f"{result.stdout}\n{result.stderr}"
                )
            report = json.loads(result.stdout)
            findings = report["results"] if tool == "bandit" else report
            if tool == "bandit" and report["errors"]:
                raise RuntimeError(f"Bandit control analysis errors: {report['errors']}")
            rules = {finding[key] for finding in findings}
            expected = {rule} if fixture == positive else set()
            if rules != expected:
                raise RuntimeError(f"{fixture.name}: findings {rules}, expected {expected}")
            print(f"{tool} {fixture.name}: exit {code}; rules {sorted(rules)}", flush=True)


if __name__ == "__main__":
    main()
