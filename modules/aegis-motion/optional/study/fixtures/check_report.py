"""Classify discrepancies in the fictional Study CSV."""

import argparse
import csv
from pathlib import Path
import re
import sys

FIELDS = ("item_id", "expected", "observed")
ITEM_ID = re.compile(r"[A-Z][A-Z0-9_-]{0,31}")


def classify(path):
    with path.open(encoding="utf-8", newline="") as source:
        records = csv.DictReader(source, strict=True)
        if records.fieldnames != list(FIELDS):
            raise ValueError("expected columns item_id,expected,observed")
        result = []
        used = set()
        for record in records:
            if None in record or None in record.values():
                raise ValueError(f"row {records.line_num} must have three fields")
            item = record["item_id"]
            if not ITEM_ID.fullmatch(item) or item in used:
                raise ValueError(f"row {records.line_num} needs a unique, valid item ID")
            try:
                expected = int(record["expected"], 10)
                observed = int(record["observed"], 10)
            except ValueError as exc:
                raise ValueError(f"row {records.line_num} needs two integer amounts") from exc
            used.add(item)
            result.append((item, expected, observed, "MATCH" if expected == observed else "REVIEW"))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="fictional CSV with expected and observed amounts")
    args = parser.parse_args()
    try:
        report = classify(args.input)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow((*FIELDS, "status"))
    writer.writerows(report)


if __name__ == "__main__":
    main()
