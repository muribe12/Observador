"""Reload local modules that changed on disk since the running process imported them.

A hosted app can receive new code (a git pull) while its Python process keeps the old versions of
the imported helper modules in memory: the main script is re-read on every run, but ``import x``
returns the stale module, which breaks with errors such as ``AttributeError: module ... has no
attribute``. Call ``refresh_local_modules`` before the local imports.

* In a fresh process nothing is imported yet, so nothing is reloaded.
* In a process that already had modules loaded, the first call reloads all of them once.
* Afterwards a module is reloaded only when its file's modification time changes.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

_SEEN: dict[str, int] = {}
_STARTED = False


def _local_modules(app_dir: Path) -> list:
    modules = []
    for name, module in list(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if not path or name in {"__main__", __name__}:
            continue
        try:
            file = Path(path).resolve()
        except OSError:
            continue
        if file.parent == app_dir and file.suffix == ".py" and not name.startswith("test_"):
            modules.append((name, module, file))
    return modules


def refresh_local_modules(app_dir: Path | str) -> list[str]:
    """Reload stale local modules (dependencies first); returns the names reloaded."""
    global _STARTED
    folder = Path(app_dir).resolve()
    found = _local_modules(folder)
    stale = []
    for name, module, file in found:
        mtime = file.stat().st_mtime_ns
        if (not _STARTED and name not in _SEEN) or (name in _SEEN and _SEEN[name] != mtime):
            stale.append((name, module, mtime))
        _SEEN.setdefault(name, mtime)
    _STARTED = True
    reloaded = []
    # Dependencies can be registered before or after their dependents, so a few passes make every
    # ``from dep import name`` see the new version of ``dep``.
    for _ in range(3):
        for name, module, mtime in stale:
            if name not in sys.modules:
                continue
            try:
                importlib.reload(module)
                _SEEN[name] = mtime
                if name not in reloaded:
                    reloaded.append(name)
            except Exception:  # a broken module must surface in the normal import below
                sys.modules.pop(name, None)
    return reloaded
