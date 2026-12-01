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

    asked = []
    if scenario.startswith("updates"):
        # GitHub stands in: a newer release than this one
        (Path(home) / "settings.json").write_text(json.dumps({"check_updates": scenario == "updates_on"}))
        rel = g.du.Release("99.0.0", "v99.0.0", "**New.** Things.", g.du.RELEASES + "/tag/v99.0.0", {})
        g.du.check = lambda: (asked.append(1), rel)[1]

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
               "detail": app.l_detail.get("1.0", "end"),
               "links": sorted(set(app.links.values())),
               "report": bool(app.result and app.result.html_path.exists()),
               "settings": (Path(home) / "settings.json").exists()}
        # the Results tab: a list, and the selected item's lines
        root.update()
        # it says where the full report is, with a link to open it, in the window and on the status line
        out["notice"] = app.l_notice.get("1.0", "end")
        out["notice_shown"] = bool(app.l_notice.winfo_ismapped())
        out["status"] = str(app.l_status.cget("text"))
        # sized for the font, whatever the display scale: rows tall enough, short columns wide enough, the list
        # given half the space rather than squeezed by the item's lines
        from tkinter import font as tkfont, ttk
        fnt = tkfont.nametofont("TkDefaultFont")
        out["rowheight"] = int(ttk.Style().lookup("Treeview", "rowheight"))
        out["linespace"] = fnt.metrics("linespace")
        out["tier_fits"] = int(app.tree.column("tier", "width")) >= fnt.measure("Worth a look")
        out["when_fits"] = int(app.tree.column("when", "width")) >= fnt.measure("2026-10-20 19:58")
        out["sash"] = app.sash_placed
        out["list_rows"] = app.tree.winfo_height() // max(1, out["rowheight"])
        out["rows"] = len(app.tree.get_children())
        first = app.tree.get_children()[0]
        app.tree.selection_set(first)
        root.update()
        out["shown"] = app.detail.get("1.0", "end")
        # sorting: a heading click sorts by it, a second click reverses it
        app.v_show["low"].set(True)
        app.sort_by("when")
        root.update()
        out["when_desc"] = [app.tree.set(i, "when") for i in app.tree.get_children()]
        app.sort_by("when")
        out["when_asc"] = [app.tree.set(i, "when") for i in app.tree.get_children()]
        app.sort_by("kind")
        out["kinds"] = [app.tree.set(i, "kind") for i in app.tree.get_children()]
        out["heading"] = app.tree.heading("kind")["text"]
        app.sort_by("tier")
        # a count opens the report in the browser at that view
        opened = []
        g.webbrowser.open = lambda url, *a, **k: opened.append(url)
        app.open_in_report("findings?sev=high")
        out["opened"] = opened
        out["jump"] = (g.reports_dir() / "open-finding.html").read_text(encoding="utf-8")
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
        root.geometry(f"{app.u(820)}x{app.u(610)}")
        root.update()
        out = {"saved": True, "size": [root.winfo_width(), root.winfo_height()]}
        app.on_close()
    elif scenario.startswith("updates"):
        t0 = time.time()
        while time.time() - t0 < 5:
            root.update()
            time.sleep(0.05)
        menu = app.help_menu
        out = {"asked": len(asked), "status": str(app.l_status.cget("text")),
               "menu": [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)
                        if menu.type(i) == "command"],
               "option": app.v_upd.get()}
        if scenario == "updates_off":  # Help → Check for updates asks, and shows what's new
            app.check_updates(True)
            t0 = time.time()
            while app.upd_win is None and time.time() - t0 < 5:
                root.update()
                time.sleep(0.05)
            out["asked_after_click"] = len(asked)
            out["dialog"] = app.upd_win is not None
        root.destroy()
    elif scenario == "update_wont_start":
        # Driftwatch.exe is swapped but the new one won't start: the old one goes back before anything says so
        said, undone = [], []
        g.messagebox.askyesno = lambda title, msg, **k: (said.append(msg), False)[1]

        def no_start(*a, **k):
            raise OSError("blocked by antivirus")
        g.du.spawn = no_start
        g.du.undo_onefile = lambda exe, old: undone.append((exe.name, old.name))
        exe = Path(home) / "Driftwatch.exe"
        lay = g.du.Layout("onefile", exe, Path(home))
        app.update_ready(lay, (exe, exe.with_name("Driftwatch.exe.old")))
        out = {"undone": undone, "said": said[:]}

        def stuck(exe, old):
            raise OSError("in use")
        g.du.undo_onefile = stuck
        said.clear()
        app.update_ready(lay, (exe, exe.with_name("Driftwatch.exe.old")))
        out["said_stuck"] = said[:]
        root.destroy()
    elif scenario == "load":
        root.update()
        out = {"repos": list(app.lst.get(0, "end")), "since": app.v_since.get(),
               "size": [root.winfo_width(), root.winfo_height()]}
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
        self.assertIn("refusals and flags", out["detail"])
        self.assertIn("flags", out["links"])
        self.assertIn("findings?sev=high", " ".join(out["links"]))
        self.assertEqual(out["when_desc"], sorted(out["when_desc"], reverse=True))
        self.assertEqual(out["when_asc"], sorted(out["when_asc"]))
        self.assertEqual([k.lower() for k in out["kinds"]], sorted(k.lower() for k in out["kinds"]))
        self.assertTrue(out["heading"].endswith("▲"))
        self.assertTrue(out["opened"])
        self.assertIn("#findings?sev=high", out["jump"])
        self.assertTrue(out["report"])
        self.assertTrue(out["settings"])
        self.assertGreater(out["rows"], 0)
        self.assertIn("Why it's here", out["shown"])
        self.assertEqual(out["after_dismiss"], out["high_before"] - 1)
        self.assertTrue(out["saved"])
        self.assertTrue(out["report_says"])
        # 1.3.2 on a 150% screen: the report opened behind Chrome and nothing in the window said where it was
        self.assertTrue(out["notice_shown"])
        self.assertIn("full report", out["notice"])
        self.assertIn("open it in your browser", out["notice"])
        self.assertIn("", out["links"])  # the notice's link opens the whole report
        self.assertIn("browser", out["status"])
        # ...and rows were cut off, columns too narrow, the list squeezed to two rows
        self.assertGreaterEqual(out["rowheight"], out["linespace"])
        self.assertTrue(out["tier_fits"])
        self.assertTrue(out["when_fits"])
        self.assertTrue(out["sash"])
        self.assertGreaterEqual(out["list_rows"], 3)

    def test_no_update_check_unless_asked(self):
        out = run_child("updates_off", self.home.name)
        self.assertEqual(out["asked"], 0, "it asked GitHub without being asked to")
        self.assertFalse(out["option"])
        self.assertIn("Check for updates…", out["menu"])
        self.assertEqual(out["asked_after_click"], 1)
        self.assertTrue(out["dialog"])

    def test_update_check_at_start_when_turned_on(self):
        out = run_child("updates_on", self.home.name)
        self.assertEqual(out["asked"], 1)
        self.assertIn("99.0.0 is out", out["status"])

    def test_an_update_that_wont_start_is_put_back(self):
        out = run_child("update_wont_start", self.home.name)
        self.assertEqual(out["undone"], [["Driftwatch.exe", "Driftwatch.exe.old"]])
        self.assertIn("The old one is back", out["said"][0])
        self.assertIn("Driftwatch is as it was", out["said"][0])
        # if it can't be put back, it says how to do it by hand, and not that nothing changed
        self.assertIn("Rename Driftwatch.exe.old to Driftwatch.exe", out["said_stuck"][0])
        self.assertNotIn("as it was", out["said_stuck"][0])

    def test_settings_survive_a_restart(self):
        saved = run_child("save", self.home.name)
        out = run_child("load", self.home.name)
        self.assertIn("/somewhere/code", out["repos"])
        self.assertEqual(out["since"], "2026-10-01")
        self.assertEqual(out["size"], saved["size"])  # the window opens at the size you left it


class CommandLineUpdateTest(unittest.TestCase):
    """Driftwatch.exe --update when the new program won't start: the old one goes back, or it says how to put it back
    (second outside review, 1.4.1)."""

    def setUp(self):
        try:
            sys.path.insert(0, str(HERE.parent))
            import driftwatch_gui
        except ImportError:  # no tkinter in this Python
            self.skipTest("no tkinter")
        self.g = driftwatch_gui

    def run_update(self, undo):
        import contextlib
        import io
        from types import SimpleNamespace
        from unittest import mock
        du = self.g.du
        exe = Path(tempfile.gettempdir()) / "dw-test" / du.EXE
        rel = SimpleNamespace(newer=True, version="9.9.9", page="https://example.invalid")

        def no_start(*a, **k):
            raise OSError("blocked")
        out = io.StringIO()
        with mock.patch.multiple(du, layout=lambda: du.Layout("onefile", exe, exe.parent), check=lambda: rel,
                                 current_version=lambda: "1.0.0", can_install=lambda lay: True,
                                 install_onefile=lambda rel, lay, progress=None: (exe, exe.with_name(du.EXE + ".old")),
                                 spawn=no_start, undo_onefile=undo), contextlib.redirect_stdout(out):
            code = self.g.update_from_command_line(["--update"])
        return code, out.getvalue()

    def test_put_back(self):
        code, out = self.run_update(lambda exe, old: None)
        self.assertEqual(code, 1)
        self.assertIn("the old one is back", out)

    def test_couldnt_put_back(self):
        def stuck(exe, old):
            raise OSError("in use")
        code, out = self.run_update(stuck)
        self.assertEqual(code, 1)
        self.assertIn("Rename Driftwatch.exe.old to Driftwatch.exe", out)


class ScaleTest(unittest.TestCase):
    """Sizes in pixels follow the display scale; opening a page lets the browser come forward."""

    def setUp(self):
        try:
            sys.path.insert(0, str(HERE.parent))
            import driftwatch_gui
        except ImportError:  # no tkinter in this Python
            self.skipTest("no tkinter")
        self.g = driftwatch_gui

    def test_screen_scale(self):
        class Fake:
            def __init__(self, dpi):
                self.dpi = dpi

            def winfo_fpixels(self, _what):
                return self.dpi
        self.assertEqual(self.g.screen_scale(Fake(144.0)), 1.5)
        self.assertEqual(self.g.screen_scale(Fake(120.0)), 1.25)
        self.assertEqual(self.g.screen_scale(Fake(96.0)), 1.0)
        self.assertEqual(self.g.screen_scale(Fake(72.0)), 1.0)  # macOS counts in points: never shrink

    def test_open_url_opens_the_page(self):
        opened, keep = [], self.g.webbrowser.open
        self.g.webbrowser.open = lambda url, *a, **k: opened.append(url)
        try:
            self.g.open_url("file:///x/report.html")
        finally:
            self.g.webbrowser.open = keep
        self.assertEqual(opened, ["file:///x/report.html"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        print(json.dumps(child(sys.argv[2], sys.argv[3])))
        sys.exit(0)
    unittest.main()
