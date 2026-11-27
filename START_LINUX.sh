#!/bin/sh
set -eu
suite_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${AEGIS_PYTHON:-python3}" -I -B "$suite_root/workbench.py" doctor
