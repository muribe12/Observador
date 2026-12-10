"""module_refresh: a process that kept an old helper module must pick up the new file."""

import importlib
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

APP_DIR = Path(__file__).resolve().parent


def _write(path: Path, text: str, mtime_offset: float) -> None:
    path.write_text(text, encoding="utf-8")
    stamp = time.time() + mtime_offset
    os.utime(path, (stamp, stamp))


class ModuleRefreshTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(APP_DIR))
        import module_refresh
        self.mr = importlib.reload(module_refresh)  # clean state for each test
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.dir = Path(self.folder.name).resolve()
        sys.path.insert(0, str(self.dir))
        self.names = []

    def tearDown(self):
        for name in self.names:
            sys.modules.pop(name, None)
        sys.path.remove(str(self.dir))
        self.folder.cleanup()

    def module(self, name, text, offset=0):
        _write(self.dir / f"{name}.py", text, offset)
        self.names.append(name)
        return importlib.import_module(name)

    def test_stale_module_in_a_running_process_is_reloaded_once(self):
        old = self.module("obs_fake_a", "VALUE = 1\n")
        _write(self.dir / "obs_fake_a.py", "VALUE = 1\nNEW = 2\n", 5)  # deploy replaces the file
        self.assertFalse(hasattr(old, "NEW"))
        self.assertEqual(self.mr.refresh_local_modules(self.dir), ["obs_fake_a"])
        self.assertEqual(sys.modules["obs_fake_a"].NEW, 2)
        self.assertEqual(self.mr.refresh_local_modules(self.dir), [])  # nothing changed since

    def test_fresh_process_reloads_nothing_and_later_edits_are_picked_up(self):
        self.assertEqual(self.mr.refresh_local_modules(self.dir), [])  # nothing imported yet
        self.module("obs_fake_b", "X = 1\n")
        self.assertEqual(self.mr.refresh_local_modules(self.dir), [])  # recorded, not reloaded
        _write(self.dir / "obs_fake_b.py", "X = 2\n", 10)
        self.assertEqual(self.mr.refresh_local_modules(self.dir), ["obs_fake_b"])
        self.assertEqual(sys.modules["obs_fake_b"].X, 2)

    def test_dependencies_are_reloaded_before_their_dependents(self):
        self.module("obs_fake_dep", "NAME = 'old'\n")
        self.module("obs_fake_user", "from obs_fake_dep import NAME\nSEEN = NAME\n")
        _write(self.dir / "obs_fake_dep.py", "NAME = 'new'\n", 5)
        _write(self.dir / "obs_fake_user.py", "from obs_fake_dep import NAME\nSEEN = NAME\n", 5)
        self.mr.refresh_local_modules(self.dir)
        self.assertEqual(sys.modules["obs_fake_user"].SEEN, "new")

    def test_main_script_calls_it_before_the_local_imports(self):
        source = (APP_DIR / "streamlit_app.py").read_text(encoding="utf-8")
        call = source.index("module_refresh.refresh_local_modules(")
        for line in ("from dashboard_assistant import", "import executive_drilldown", "import duration_review"):
            self.assertLess(call, source.index(line), line)

    def test_a_broken_module_is_dropped_so_the_normal_import_reports_it(self):
        self.module("obs_fake_c", "OK = 1\n")
        _write(self.dir / "obs_fake_c.py", "def broken(:\n", 5)
        self.mr.refresh_local_modules(self.dir)
        self.assertNotIn("obs_fake_c", sys.modules)


if __name__ == "__main__":
    unittest.main()
