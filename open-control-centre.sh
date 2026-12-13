#!/usr/bin/env sh
cd -- "$(dirname -- "$0")" || exit 1
exec python3.14 -B actualic_control_centre_terminal.py "$@"
