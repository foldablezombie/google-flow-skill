#!/bin/sh
set -eu
root=$(CDPATH='' cd -P "$(dirname "$0")" && pwd)
exec python3 -X utf8 "$root/google-flow/scripts/integration.py" uninstall
