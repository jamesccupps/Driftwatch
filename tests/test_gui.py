"""The window, driven the way a person would: fill in the sources, press Run, read the result.

Each scenario runs in a fresh Python process with one window, as the app itself does: Tk 9 on macOS crashes when
one process creates and destroys several Tk interpreters in a row, which is a test-harness pattern, not the app's.
Skipped where there's no Tk or no screen (CI's Linux legs run it under a virtual display).
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def child(scenario: str, home: str) -> dict:
    """Runs in the child process: one Tk root, one App, then a JSON verdict on stdout."""
    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(HERE))
    os.environ["DRIFTWATCH_HOME"] = home
    import tkinter as tk

    import driftwatch_gui as g
    import fixtures

    root = tk.Tk()
    app = g.App(root)
    out: dict = {}
    if scenario == "audit":
        world = tempfile.mkdtemp()
        repo, cdir, chats = fixtures.build(Path(world))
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
        out = {"done": app.result is not None,
               "high": app.result.counts()["high"] if app.result else 0,
               "detail": app.l_detail.cget("text"),
               "report": bool(app.result and app.result.html_path.exists()),
               "settings": (Path(home) / "settings.json").exists()}
        # the Results tab: a list, and the selected item's lines
        root.update()
        out["rows"] = len(app.tree.get_children())
        first = app.tree.get_children()[0]
        app.tree.selection_set(first)
        root.update()
        out["shown"] = app.detail.get("1.0", "end")
        # "Not a problem": out of the counts, saved, and the report rewritten without it
        high = app.result.counts()["high"]
        app.toggle_dismiss()
        root.update()
        out["after_dismiss"] = app.result.counts()["high"]
        out["high_before"] = high
        out["saved"] = (Path(home) / "dismissed.json").exists()
        out["report_says"] = "as not a problem" in app.result.html_path.read_text(encoding="utf-8")
        root.destroy()
    elif scenario == "save":
        app.lst.insert("end", "/somewhere/code")
        app.v_since.set("2026-10-01")
        app.on_close()
        out = {"saved": True}
    elif scenario == "load":
        out = {"repos": list(app.lst.get(0, "end")), "since": app.v_since.get()}
        root.destroy()
    return out


def run_child(scenario: str, home: str) -> dict:
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--child", scenario, home],
                       capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise AssertionError(f"child '{scenario}' exited {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-4000:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def have_tk() -> bool:
    probe = "import tkinter as tk; r = tk.Tk(); r.destroy()"
    try:
        return subprocess.run([sys.executable, "-c", probe], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


HAVE_TK = have_tk()


@unittest.skipUnless(HAVE_TK, "no Tk or no display")
class GuiTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)

    def test_window_runs_an_audit(self):
        out = run_child("audit", self.home.name)
        self.assertTrue(out["done"], "the audit didn't finish")
        self.assertGreater(out["high"], 0)
        self.assertIn("Refusals and flags", out["detail"])
        self.assertTrue(out["report"])
        self.assertTrue(out["settings"])
        self.assertGreater(out["rows"], 0)
        self.assertIn("Why it's here", out["shown"])
        self.assertEqual(out["after_dismiss"], out["high_before"] - 1)
        self.assertTrue(out["saved"])
        self.assertTrue(out["report_says"])

    def test_settings_survive_a_restart(self):
        run_child("save", self.home.name)
        out = run_child("load", self.home.name)
        self.assertIn("/somewhere/code", out["repos"])
        self.assertEqual(out["since"], "2026-10-01")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        print(json.dumps(child(sys.argv[2], sys.argv[3])))
        sys.exit(0)
    unittest.main()
