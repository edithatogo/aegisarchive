#!/bin/sh
set -eu
suite_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
suite_python=${AEGIS_PYTHON:-"$suite_root/.venv/bin/python"}
if ! command -v "$suite_python" >/dev/null 2>&1; then
    printf '%s\n' 'Set AEGIS_PYTHON to the qualified Python 3.15 interpreter.' >&2
    exit 2
fi
exec "$suite_python" -I -B "$suite_root/workbench.py" doctor
