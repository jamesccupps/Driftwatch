"""The window, driven the way a person would: fill in the sources, press Run, read the result.
Skipped where there's no Tk or no screen (CI's Linux legs run it under a virtual display)."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

try:
    import tkinter as tk
    _r = tk.Tk()
    _r.destroy()
    HAVE_TK = True
except Exception:  # noqa: BLE001 - no Tk, or no display
    HAVE_TK = False


@unittest.skipUnless(HAVE_TK, "no Tk or no display")
class GuiTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        os.environ["DRIFTWATCH_HOME"] = self.home.name

    def tearDown(self):
        os.environ.pop("DRIFTWATCH_HOME", None)
        self.home.cleanup()

    def test_window_runs_an_audit(self):
        import driftwatch_gui as g
        import fixtures
        world = tempfile.TemporaryDirectory()
        self.addCleanup(world.cleanup)
        repo, cdir, chats = fixtures.build(Path(world.name))
        root = tk.Tk()
        try:
            app = g.App(root)
            app.lst.delete(0, "end")
            app.lst.insert("end", str(repo))
            app.v_repos.set(True)
            app.v_sdir.set(str(cdir))
            app.v_sessions.set(True)
            app.v_cpath.set(str(chats))
            app.v_chats.set(True)
            app.v_open.set(False)
            app.v_new.set(False)
            app.start()
            t0 = time.time()
            while app.result is None and time.time() - t0 < 120:
                root.update()
                time.sleep(0.05)
            self.assertIsNotNone(app.result, "the audit didn't finish")
            self.assertGreater(app.result.counts()["high"], 0)
            self.assertIn("Refusals and flags", app.l_detail.cget("text"))
            self.assertTrue(app.result.html_path.exists())
            self.assertTrue((Path(self.home.name) / "settings.json").exists())
        finally:
            root.destroy()

    def test_settings_survive_a_restart(self):
        import driftwatch_gui as g
        root = tk.Tk()
        app = g.App(root)
        app.lst.insert("end", "/somewhere/code")
        app.v_since.set("2026-10-01")
        app.on_close()
        root = tk.Tk()
        try:
            app = g.App(root)
            self.assertIn("/somewhere/code", app.lst.get(0, "end"))
            self.assertEqual(app.v_since.get(), "2026-10-01")
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
