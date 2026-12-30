"""Operating-system support shared by the skill, the installer and Capsule handoff."""
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

BROWSER = 'iab'
FLOW_URL = 'https://flow.google.com/'


def utf8_cli():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure') and not stream.isatty():
            stream.reconfigure(encoding='utf-8')


@contextmanager
def file_lock(path, timeout=120):
    """Serialize through one persistent lock file. Kernel releases it on process exit."""
    with Path(path).open('a+b') as f:
        if os.name == 'nt':
            import msvcrt
            # Lock byte zero, even for empty lock files from a previous version.
            f.seek(0)
            deadline=time.monotonic()+timeout
            while True:
                try:
                    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                    break
                except PermissionError:
                    if time.monotonic()>=deadline:
                        raise TimeoutError('다른 Flow 작업이 진행 중입니다. 상태를 다시 확인하세요.')
                    time.sleep(.1)
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX)
            yield
