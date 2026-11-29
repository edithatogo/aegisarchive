#!/bin/sh
set -eu

fixture=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
root=$(CDPATH= cd "$fixture/../../../../.." && pwd -P)
python=${AEGIS_TEST_PYTHON:-"$root/.venv/bin/python"}
"$python" -c 'import sys; assert sys.version_info[:2] == (3, 15), sys.version'

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
"$python" "$fixture/check_report.py" "$fixture/input.csv" > "$scratch/result.csv"
cmp "$fixture/expected.csv" "$scratch/result.csv"

printf 'item_id,expected,observed\nALPHA,1,1\nBETA,2,invalid\n' > "$scratch/invalid.csv"
if "$python" "$fixture/check_report.py" "$scratch/invalid.csv" > "$scratch/partial.csv" 2> "$scratch/error.log"; then
    printf '%s\n' 'Malformed fixture unexpectedly passed' >&2
    exit 1
else
    test "$?" -eq 2
fi
test ! -s "$scratch/partial.csv"
grep -q 'needs two integer amounts' "$scratch/error.log"
printf '%s\n' 'Study fixture matched the reference report and rejected malformed input'
