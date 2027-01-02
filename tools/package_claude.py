#!/usr/bin/env python3
"""Build the Claude upload from exactly the files shipped by the Claude Code installer."""
import argparse
import sys
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'google-flow/scripts'))
from integration import payload_for


def build(destination):
    payload = payload_for('claude')
    payload[Path('LICENSE')] = (ROOT/'LICENSE').read_bytes()
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Fixed timestamps, modes and storage keep the archive reproducible across hosts.
    with ZipFile(destination, 'w', compression=ZIP_STORED) as z:
        for path, data in sorted(payload.items(), key=lambda pair: pair[0].as_posix()):
            entry = ZipInfo('google-flow/' + path.as_posix())
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data.replace(b'\r\n', b'\n'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'dist/google-flow-claude.zip')
    args = parser.parse_args()
    build(args.output)
    print(args.output)
