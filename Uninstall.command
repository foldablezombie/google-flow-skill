#!/bin/zsh
set -eu
exec python3 -X utf8 "${0:A:h}/google-flow/scripts/integration.py" uninstall
