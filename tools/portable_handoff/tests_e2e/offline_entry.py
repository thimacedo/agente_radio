"""Run an actual portable CLI with network and child-process attempts denied.

This wrapper is solely a test boundary, not a production security sandbox.
"""
import os
import runpy
import sys
from pathlib import Path


def forbid(event, args):
    # Local hostname introspection does not open a socket or contact a network.
    if (event.startswith('socket.') and event != 'socket.gethostname') or event in {'subprocess.Popen', 'os.system', 'os.spawn', 'os.exec'}:
        raise PermissionError('E2E offline guard denied: ' + event)


def main():
    entry = Path(sys.argv[1]).resolve(strict=True)
    clone = Path(os.environ['E2E_CLONE_ROOT']).resolve(strict=True)
    if not entry.is_relative_to(clone) or entry.suffix != '.py':
        raise RuntimeError('Entry must be a Python file inside the isolated clone')
    sys.addaudithook(forbid)
    sys.argv = [str(entry), *sys.argv[2:]]
    sys.path.insert(0, str(entry.parent))
    runpy.run_path(str(entry), run_name='__main__')


if __name__ == '__main__':
    main()
