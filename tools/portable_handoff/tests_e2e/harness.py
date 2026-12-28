"""Independent integration harness; never points at production input directories."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTABLE = HERE.parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return path


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


class IsolatedClone:
    def __init__(self, parts=('reconciler', 'resume')):
        self.temp = tempfile.TemporaryDirectory(prefix='radio-handoff-e2e-')
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'clone'
        self.root.mkdir()
        for part in parts:
            src = PORTABLE / part
            if not src.is_dir():
                self.close()
                raise FileNotFoundError(f'Entrypoint directory not ready: {part}')
            dst = self.root / part
            # Only authored source and documentation; no caches, audio, or credentials.
            for path in src.rglob('*'):
                if path.is_symlink() or not path.is_file() or path.suffix not in ('.py', '.json', '.md'):
                    continue
                if '__pycache__' in path.parts:
                    continue
                out = dst / path.relative_to(src)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, out)
        self.workspace = self.base / 'workspace'
        self.workspace.mkdir()
        self.stage = self.base / 'stage'
        self.stage.mkdir()
        self.state = self.base / 'state'
        self.state.mkdir()

    def close(self):
        self.temp.cleanup()

    def run(self, entry: str, *args: object, parse_json=True):
        # Deliberately do not inherit OAuth tokens, HTTP proxy, app credentials, or PYTHONPATH.
        env = {k: os.environ[k] for k in ('SystemRoot', 'WINDIR', 'PATH', 'COMSPEC', 'PATHEXT', 'LANG') if k in os.environ}
        env.update(E2E_CLONE_ROOT=str(self.root), TEMP=str(self.base), TMP=str(self.base),
                   PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
        entrypath = self.root / entry
        if not entrypath.is_file():
            raise FileNotFoundError(f'Actual CLI not ready: {entry}')
        result = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'offline_entry.py'),
                                 str(entrypath), *map(str, args)], cwd=self.workspace, env=env,
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
        if not parse_json:
            return result, None
        try:
            body = json.loads(result.stdout)
        except ValueError as e:
            raise AssertionError(f'CLI {entry} returned non-JSON stdout, exit={result.returncode}:\n{result.stdout}\n{result.stderr}') from e
        return result, body
