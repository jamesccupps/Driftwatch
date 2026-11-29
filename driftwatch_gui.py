#!/usr/bin/env python3
"""Driftwatch window: pick what to check, press Run, open the report.

Double-click Driftwatch.cmd (Windows) or run:  python driftwatch_gui.py
Everything it does is in driftwatch.py; this file is only the window.
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import driftwatch as dw  # noqa: E402

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402
from tkinter import font as tkfont  # noqa: E402

APP = "Driftwatch"
REPO = "https://github.com/jamesccupps/Driftwatch"
ICON_PNG = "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"
SEV_COLORS = {"high": "#c0392b", "medium": "#b7791f", "low": "#5a6f86"}
DEFAULTS = {
    "repos": [], "use_repos": True, "use_sessions": True, "sessions_dir": "", "use_chats": False, "chats_path": "",
    "since": "", "all_commits": False, "new_only": True, "crosscheck": True,
    "llm_on": False, "llm_url": "http://localhost:11434/v1", "llm_model": "", "open_when_done": True,
    "last_report": "", "first_run": True,
}
REPO_GUESSES = ["source/repos", "Documents/GitHub", "GitHub", "git", "code", "Code", "dev", "src", "Projects",
                "PycharmProjects", "repos"]


def settings_path() -> Path:
    return dw.app_dir() / "settings.json"


def reports_dir() -> Path:
    p = dw.app_dir() / "reports"
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_settings() -> dict:
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(settings_path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return s


def save_settings(s: dict) -> None:
    try:
        settings_path().write_text(json.dumps(s, indent=1), encoding="utf-8")
    except OSError:
        pass


def open_path(p: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(p))  # noqa: S606 - opening a folder or file the user asked for
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p)])


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.s = load_settings()
        dw.prime_proxies()  # on the main thread: see dw.prime_proxies
        self.q: queue.Queue = queue.Queue()
        self.cancel = threading.Event()
        self.worker: threading.Thread | None = None
        self.result: dw.Result | None = None

        root.title(APP)
        root.minsize(640, 640)
        self.icon = None
        try:
            self.icon = tk.PhotoImage(data=ICON_PNG)
            root.iconphoto(True, self.icon)
        except tk.TclError:
            pass
        root.bind("<Destroy>", self.drop_icon, add="+")
        self.style()
        self.build()
        self.load_into_widgets()
        if self.s.get("first_run"):
            self.guess_repos()
            self.s["first_run"] = False
        self.refresh_sessions_status()
        self.find_ollama(False)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(100, self.poll)

    def drop_icon(self, event=None):
        """Delete the icon image while Tk is still alive. Left to the garbage collector, PhotoImage.__del__ runs
        after the interpreter is gone, and Tk 9 on macOS crashes on that (a second window in the same process)."""
        if event is not None and event.widget is not self.root:
            return
        ic, self.icon = self.icon, None
        if ic is not None and ic.name:
            try:
                self.root.tk.call("image", "delete", ic.name)
            except tk.TclError:
                pass
            ic.name = None

    # ------------------------------------------------------------------ look
    def style(self):
        st = ttk.Style(self.root)
        for theme in ("vista", "aqua", "clam"):
            if theme in st.theme_names():
                st.theme_use(theme)
                break
        base = ("Segoe UI", 10) if sys.platform == "win32" else None
        fam = base[0] if base else tkfont.nametofont("TkDefaultFont").actual("family")
        self.fam = fam
        if base:
            for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
                try:
                    tkfont.nametofont(name).configure(family=base[0], size=base[1])
                except tk.TclError:
                    pass
        st.configure("Title.TLabel", font=(fam, 16, "bold"))
        st.configure("Hint.TLabel", foreground="#6b6b66")
        st.configure("Run.TButton", font=(fam, 10, "bold"), padding=(14, 6))
        st.configure("TLabelframe", padding=10)

    def build(self):
        r = self.root
        outer = ttk.Frame(r, padding=(16, 12, 16, 12))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)

        head = ttk.Frame(outer)
        head.grid(row=0, column=0, sticky="ew")
        top = ttk.Frame(head)
        top.pack(fill="x")
        ttk.Label(top, text="Driftwatch", style="Title.TLabel").pack(side="left")
        mb = ttk.Menubutton(top, text="Help")
        menu = tk.Menu(mb, tearoff=False)
        menu.add_command(label="How to read the report", command=lambda: webbrowser.open(REPO + "#reading-the-report"))
        menu.add_command(label="How to check Driftwatch isn't biased", command=lambda: webbrowser.open(REPO + "/blob/main/REVIEW.md"))
        menu.add_separator()
        menu.add_command(label="Report a missed finding or a false alarm…",
                         command=lambda: webbrowser.open(REPO + "/issues/new?template=detection.yml"))
        menu.add_command(label="Report a problem…", command=lambda: webbrowser.open(REPO + "/issues/new?template=bug_report.yml"))
        menu.add_separator()
        menu.add_command(label="About Driftwatch", command=self.about)
        mb["menu"] = menu
        mb.pack(side="right")
        ttk.Label(head, text="Checks AI agent work for silent changes: rules it made up, things it dropped, "
                  "instructions it overrode, refusals and flags.", style="Hint.TLabel", wraplength=600,
                  justify="left").pack(anchor="w", pady=(0, 8))
        self.wrap_labels = [head.winfo_children()[-1]]

        nb = ttk.Notebook(outer)
        nb.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        outer.rowconfigure(1, weight=1)
        self.nb = nb
        # --- what to check
        src = ttk.Frame(nb, padding=10)
        nb.add(src, text="What to check")
        src.columnconfigure(1, weight=1)

        self.v_repos = tk.BooleanVar()
        ttk.Checkbutton(src, text="Code repositories", variable=self.v_repos).grid(row=0, column=0, sticky="w")
        ttk.Label(src, text="A repo, or a folder with repos in it", style="Hint.TLabel").grid(row=0, column=1, sticky="w")
        lf = ttk.Frame(src)
        lf.grid(row=1, column=0, columnspan=3, sticky="nsew", pady=(4, 8))
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(2, weight=1)
        src.rowconfigure(1, weight=1, minsize=80)
        self.lst = tk.Listbox(lf, height=4, activestyle="none", selectmode="extended", relief="solid", borderwidth=1,
                              highlightthickness=0)
        self.lst.grid(row=0, column=0, rowspan=3, sticky="nsew")
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.lst.yview)
        sb.grid(row=0, column=1, rowspan=3, sticky="ns")
        self.lst.configure(yscrollcommand=sb.set)
        ttk.Button(lf, text="Add folder…", command=self.add_repo).grid(row=0, column=2, sticky="ew", padx=(8, 0))
        ttk.Button(lf, text="Remove", command=self.remove_repo).grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=4)

        self.v_sessions = tk.BooleanVar()
        ttk.Checkbutton(src, text="Claude Code sessions", variable=self.v_sessions,
                        command=self.refresh_sessions_status).grid(row=2, column=0, sticky="w")
        self.v_sdir = tk.StringVar()
        e = ttk.Entry(src, textvariable=self.v_sdir)
        e.grid(row=2, column=1, sticky="ew", padx=(8, 8))
        e.bind("<FocusOut>", lambda _e: self.refresh_sessions_status())
        ttk.Button(src, text="Browse…", command=self.pick_sessions).grid(row=2, column=2)
        self.l_sessions = ttk.Label(src, text="", style="Hint.TLabel", wraplength=480, justify="left")
        self.l_sessions.grid(row=3, column=1, columnspan=2, sticky="w", padx=(8, 0), pady=(0, 6))

        self.v_chats = tk.BooleanVar()
        ttk.Checkbutton(src, text="claude.ai chats", variable=self.v_chats).grid(row=4, column=0, sticky="w")
        self.v_cpath = tk.StringVar()
        ttk.Entry(src, textvariable=self.v_cpath).grid(row=4, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(src, text="Browse…", command=self.pick_chats).grid(row=4, column=2)
        hl = ttk.Label(src, text="Uses your data export zip. How do I get it?", style="Hint.TLabel", cursor="hand2")
        hl.grid(row=5, column=1, columnspan=2, sticky="w", padx=(8, 0))
        hl.bind("<Button-1>", lambda _e: self.export_help())

        # --- options tab
        tab2 = ttk.Frame(nb, padding=10)
        nb.add(tab2, text="Options")
        tab2.columnconfigure(0, weight=1)
        opt = ttk.LabelFrame(tab2, text="What to include")
        opt.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        opt.columnconfigure(3, weight=1)
        ttk.Label(opt, text="Only work since").grid(row=0, column=0, sticky="w")
        self.v_since = tk.StringVar()
        ttk.Entry(opt, textvariable=self.v_since, width=12).grid(row=0, column=1, sticky="w", padx=8)
        ttk.Label(opt, text="YYYY-MM-DD, blank for everything", style="Hint.TLabel").grid(row=0, column=2, columnspan=2, sticky="w")
        self.v_all = tk.BooleanVar()
        self.v_new = tk.BooleanVar()
        self.v_cross = tk.BooleanVar()
        self.v_open = tk.BooleanVar()
        cols = ttk.Frame(opt)
        cols.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        ttk.Checkbutton(cols, text="Every commit, not only agent ones", variable=self.v_all).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(cols, text="Mark what the last run found", variable=self.v_new).grid(row=1, column=0, sticky="w")
        ttk.Checkbutton(cols, text="Plain keyword cross-check", variable=self.v_cross).grid(row=0, column=1, sticky="w", padx=(24, 0))
        ttk.Checkbutton(cols, text="Open the report when done", variable=self.v_open).grid(row=1, column=1, sticky="w", padx=(24, 0))

        # --- second opinion (details in a dialog)
        so = ttk.LabelFrame(tab2, text="Second opinion (optional)")
        so.grid(row=1, column=0, sticky="ew")
        so.columnconfigure(1, weight=1)
        self.v_llm = tk.BooleanVar()
        self.v_url = tk.StringVar()
        self.v_model = tk.StringVar()
        self.v_key = tk.StringVar(value=os.environ.get("DRIFTWATCH_LLM_KEY", ""))
        self.models: list[str] = []
        ttk.Checkbutton(so, text="Have a different model review what's flagged", variable=self.v_llm,
                        command=self.update_llm_label).grid(row=0, column=0, sticky="w")
        ttk.Button(so, text="Set up…", command=self.llm_dialog).grid(row=0, column=2, sticky="e")
        self.l_llm = ttk.Label(so, text="", style="Hint.TLabel", wraplength=560, justify="left")
        self.l_llm.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.wrap_labels.append(self.l_llm)

        # --- run bar
        bar = ttk.Frame(outer)
        bar.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        bar.columnconfigure(0, weight=1)
        self.pb = ttk.Progressbar(bar, mode="determinate", maximum=1000)
        self.pb.grid(row=0, column=0, columnspan=5, sticky="ew")
        self.l_status = ttk.Label(bar, text="Ready.", style="Hint.TLabel")
        self.l_status.grid(row=1, column=0, sticky="w", pady=(4, 6))
        btns = ttk.Frame(bar)
        btns.grid(row=2, column=0, sticky="ew")
        self.b_run = ttk.Button(btns, text="Run audit", style="Run.TButton", command=self.start)
        self.b_run.pack(side="left")
        self.b_cancel = ttk.Button(btns, text="Cancel", command=self.stop, state="disabled")
        self.b_cancel.pack(side="left", padx=6)
        ttk.Button(btns, text="Reports folder", command=lambda: open_path(reports_dir())).pack(side="right")
        ttk.Button(btns, text="Details", command=self.show_log).pack(side="right", padx=6)
        self.b_open = ttk.Button(btns, text="Open last report", command=self.open_report)
        self.b_open.pack(side="right", padx=6)

        # --- results
        self.res = ttk.Frame(outer)
        self.res.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.l_counts = tk.Text(self.res, height=1, borderwidth=0, highlightthickness=0, wrap="word",
                                background=self.root.cget("background"), font=(self.fam, 13, "bold"))
        self.l_counts.tag_configure("high", foreground=SEV_COLORS["high"])
        self.l_counts.tag_configure("medium", foreground=SEV_COLORS["medium"])
        self.l_counts.tag_configure("low", foreground=SEV_COLORS["low"])
        self.l_detail = ttk.Label(self.res, text="", wraplength=600, justify="left")
        self.wrap_labels.append(self.l_detail)

        # --- log, shown in its own window
        self.loglines: list[str] = []
        self.log = None
        r.bind("<Configure>", self.on_resize)
        r.bind("<Return>", lambda _e: self.start() if str(self.b_run["state"]) != "disabled" else None)

    def on_resize(self, event):
        if event.widget is self.root:
            w = max(300, event.width - 80)
            for lab in self.wrap_labels:
                lab.configure(wraplength=w)

    def show_log(self):
        if self.log is not None and self.log.winfo_exists():
            self.log.winfo_toplevel().lift()
            return
        w = tk.Toplevel(self.root)
        w.title("Driftwatch: details")
        w.geometry("760x360")
        t = tk.Text(w, wrap="word", font=("Consolas", 9) if sys.platform == "win32" else ("TkFixedFont", 9))
        sb = ttk.Scrollbar(w, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.insert("end", "\n".join(self.loglines) + ("\n" if self.loglines else "(nothing yet)\n"))
        t.configure(state="disabled")
        t.see("end")
        self.log = t

    # ------------------------------------------------------------------ settings <-> widgets
    def load_into_widgets(self):
        s = self.s
        for p in s.get("repos", []):
            self.lst.insert("end", p)
        self.v_repos.set(s["use_repos"])
        self.v_sessions.set(s["use_sessions"])
        self.v_sdir.set(s.get("sessions_dir") or str(dw.default_claude_dir()))
        self.v_chats.set(s["use_chats"])
        self.v_cpath.set(s.get("chats_path", ""))
        self.v_since.set(s.get("since", ""))
        self.v_all.set(s["all_commits"])
        self.v_new.set(s["new_only"])
        self.v_cross.set(s["crosscheck"])
        self.v_open.set(s["open_when_done"])
        self.v_llm.set(s["llm_on"])
        self.v_url.set(s.get("llm_url") or DEFAULTS["llm_url"])
        self.v_model.set(s.get("llm_model", ""))
        self.update_llm_label()
        self.b_open.configure(state="normal" if s.get("last_report") and Path(s["last_report"]).exists() else "disabled")

    def collect(self) -> dict:
        s = self.s
        s.update(repos=list(self.lst.get(0, "end")), use_repos=self.v_repos.get(), use_sessions=self.v_sessions.get(),
                 sessions_dir=self.v_sdir.get().strip(), use_chats=self.v_chats.get(), chats_path=self.v_cpath.get().strip(),
                 since=self.v_since.get().strip(), all_commits=self.v_all.get(), new_only=self.v_new.get(),
                 crosscheck=self.v_cross.get(), open_when_done=self.v_open.get(), llm_on=self.v_llm.get(),
                 llm_url=self.v_url.get().strip(), llm_model=self.v_model.get().strip())
        return s

    # ------------------------------------------------------------------ pickers
    def guess_repos(self):
        home = Path.home()
        for g in REPO_GUESSES:
            p = home / g
            if p.is_dir() and dw.find_repos([str(p)]):
                self.lst.insert("end", str(p))
                return

    def add_repo(self):
        d = filedialog.askdirectory(title="A repo, or a folder with repos in it", mustexist=True)
        if not d:
            return
        d = str(Path(d))
        if d in self.lst.get(0, "end"):
            return
        n = len(dw.find_repos([d]))
        if n == 0 and not messagebox.askyesno(APP, f"No git repos found in\n{d}\n\nAdd it anyway?"):
            return
        self.lst.insert("end", d)
        self.v_repos.set(True)
        self.say(f"Added {d} ({n} repo{'s' if n != 1 else ''}).")

    def remove_repo(self):
        for i in reversed(self.lst.curselection()):
            self.lst.delete(i)

    def pick_sessions(self):
        d = filedialog.askdirectory(title="Claude Code folder (the one holding 'projects')", mustexist=True,
                                    initialdir=self.v_sdir.get() or str(Path.home()))
        if d:
            self.v_sdir.set(str(Path(d)))
            self.v_sessions.set(True)
            self.refresh_sessions_status()

    def pick_chats(self):
        f = filedialog.askopenfilename(title="claude.ai data export",
                                       filetypes=[("Export zip or conversations.json", "*.zip *.json"), ("All files", "*.*")])
        if f:
            self.v_cpath.set(str(Path(f)))
            self.v_chats.set(True)

    def export_help(self):
        messagebox.showinfo(APP, "To check your claude.ai chats:\n\n"
                            "1. On claude.ai, open Settings → Privacy and choose Export data.\n"
                            "2. You'll get an email with a download link. Download the zip.\n"
                            "3. Pick that zip here. You don't need to unzip it.\n\n"
                            "Driftwatch reads it on this computer only.")

    def refresh_sessions_status(self):
        d = Path(self.v_sdir.get().strip() or str(dw.default_claude_dir())).expanduser()
        self.sess_gen = getattr(self, "sess_gen", 0) + 1
        gen = self.sess_gen

        def work():
            n = dw.count_transcripts(d)
            txt = (f"Found {n:,} transcript{'s' if n != 1 else ''}." if n else
                   "No Claude Code transcripts here. Normally they're in .claude\\projects in your user folder.")
            self.q.put(("sessions_status", txt, gen))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ second opinion
    def update_llm_label(self, note: str | None = None):
        if note:
            self.l_llm.configure(text=note)
            return
        model, url = self.v_model.get().strip(), self.v_url.get().strip()
        local = "localhost" in url or "127.0.0.1" in url
        if not model:
            txt = ("Ollama is running here, so pick a model in Set up." if self.models else
                   "Not set up. Use a model other than the one being audited, such as a local one in Ollama.")
        else:
            txt = f"{model} at {url}" + (" (runs on this PC; nothing leaves it)" if local else "")
            if "claude" in model.lower():
                txt += ". That's the family being audited; pick another model for an independent view."
        self.l_llm.configure(text=txt)

    def find_ollama(self, loud: bool):
        """Ask the endpoint for its models off the main thread. Tk is only touched here, on the main thread:
        reading a Tk variable from another thread crashes Tk on macOS."""
        url = self.v_url.get().strip() or DEFAULTS["llm_url"]
        threading.Thread(target=lambda: self.q.put(("ollama", dw.list_ollama_models(url), loud)), daemon=True).start()

    def llm_dialog(self):
        d = tk.Toplevel(self.root)
        d.title("Second opinion")
        d.transient(self.root)
        d.resizable(True, False)
        f = ttk.Frame(d, padding=14)
        f.pack(fill="both", expand=True)
        f.columnconfigure(1, weight=1)
        ttk.Label(f, text="Any OpenAI-compatible endpoint works. Ollama on this PC is the default, and nothing leaves "
                  "the PC. For a hosted model, paste its base URL and an API key.", style="Hint.TLabel",
                  wraplength=460, justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Label(f, text="Endpoint").grid(row=1, column=0, sticky="w")
        ttk.Entry(f, textvariable=self.v_url, width=44).grid(row=1, column=1, sticky="ew", padx=8)
        ttk.Button(f, text="Find Ollama models", command=lambda: self.find_ollama(True)).grid(row=1, column=2, sticky="ew")
        ttk.Label(f, text="Model").grid(row=2, column=0, sticky="w", pady=(6, 0))
        if self.models and not self.v_model.get().strip():
            self.v_model.set(self.models[0])
        self.cb_model = ttk.Combobox(f, textvariable=self.v_model, values=self.models)
        self.cb_model.grid(row=2, column=1, sticky="ew", padx=8, pady=(6, 0))
        ttk.Button(f, text="Test", command=self.test_llm).grid(row=2, column=2, sticky="ew", pady=(6, 0))
        ttk.Label(f, text="API key").grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(f, textvariable=self.v_key, show="•").grid(row=3, column=1, sticky="ew", padx=8, pady=(6, 0))
        ttk.Label(f, text="not saved", style="Hint.TLabel").grid(row=3, column=2, sticky="w", pady=(6, 0))
        self.l_test = ttk.Label(f, text="", style="Hint.TLabel", wraplength=460, justify="left")
        self.l_test.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def done():
            if self.v_model.get().strip():
                self.v_llm.set(True)
            self.update_llm_label()
            d.destroy()
        ttk.Button(f, text="Done", command=done).grid(row=5, column=2, sticky="e", pady=(12, 0))
        d.protocol("WM_DELETE_WINDOW", done)
        d.grab_set()

    def test_llm(self):
        url, model, key = self.v_url.get().strip(), self.v_model.get().strip(), self.v_key.get().strip()
        if not url or not model:
            self.q.put(("llm_test", False, "Fill in the endpoint and the model first."))
            return
        self.q.put(("llm_test", None, f"Asking {model}…"))

        def work():
            try:
                t0 = time.time()
                txt = dw.llm_call(url, model, key, "Reply with the single word OK.", "Say OK.", timeout=120)
                self.q.put(("llm_test", True, f"{model} answered in {time.time() - t0:.1f} s: {dw.clip(txt, 60)}"))
            except Exception as e:  # noqa: BLE001 - shown to the user
                self.q.put(("llm_test", False, f"No answer from {model}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ run
    def start(self):
        s = self.collect()
        problems = []
        if not (s["use_repos"] or s["use_sessions"] or s["use_chats"]):
            problems.append("Tick at least one thing to check.")
        if s["use_repos"] and not s["repos"]:
            problems.append("Add a repo folder, or untick Code repositories.")
        if s["use_chats"] and not (s["chats_path"] and Path(s["chats_path"]).exists()):
            problems.append("Pick your claude.ai export, or untick claude.ai chats.")
        if s["since"]:
            try:
                time.strptime(s["since"], "%Y-%m-%d")
            except ValueError:
                problems.append("Write the date as YYYY-MM-DD, for example 2026-10-01.")
        if s["llm_on"] and not (s["llm_url"] and s["llm_model"]):
            problems.append("For a second opinion, fill in the endpoint and pick a model.")
        if problems:
            messagebox.showwarning(APP, "\n".join(problems))
            return
        save_settings(s)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        out = reports_dir() / f"driftwatch-{stamp}.html"
        last = reports_dir() / "last.json"
        opts = dw.Options(
            repos=s["repos"] if s["use_repos"] else None,
            sessions=(s["sessions_dir"] or "") if s["use_sessions"] else None,
            chats=s["chats_path"] if s["use_chats"] else None,
            since=s["since"] or None, all_commits=s["all_commits"], crosscheck=s["crosscheck"], out=str(out),
            baseline=str(last) if (s["new_only"] and last.exists()) else None,
            llm_url=s["llm_url"] if s["llm_on"] else None, llm_model=s["llm_model"] if s["llm_on"] else None,
            llm_key=self.v_key.get().strip())
        self.cancel.clear()
        self.b_run.configure(state="disabled")
        self.b_cancel.configure(state="normal")
        self.pb.configure(value=0)
        self.clear_results()
        self.say("Starting…")
        self.worker = threading.Thread(target=self.work, args=(opts, last), daemon=True)
        self.worker.start()

    def work(self, opts: dw.Options, last: Path):
        try:
            res = dw.run(opts, lambda m, f=None: self.q.put(("progress", m, f)), self.cancel)
            try:
                shutil.copyfile(res.json_path, last)
            except OSError:
                pass
            self.q.put(("done", res))
        except dw.Cancelled:
            self.q.put(("cancelled",))
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.q.put(("error", f"{e}", traceback.format_exc()))

    def stop(self):
        self.cancel.set()
        self.say("Stopping after the current step…")
        self.b_cancel.configure(state="disabled")

    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "progress":
                    _, text, frac = msg
                    if frac is not None:
                        self.pb.configure(value=int(frac * 1000))
                        self.say(text)
                    self.logline(text)
                elif kind == "done":
                    self.finish(msg[1])
                elif kind == "cancelled":
                    self.idle("Cancelled.")
                elif kind == "error":
                    self.logline(msg[2])
                    self.idle("Stopped with an error.")
                    messagebox.showerror(APP, f"The audit stopped:\n\n{msg[1]}\n\nDetails has the full error.")
                elif kind == "sessions_status":
                    if msg[2] == getattr(self, "sess_gen", 0):
                        self.l_sessions.configure(text=msg[1])
                elif kind == "ollama":
                    models, loud = msg[1], msg[2]
                    self.models = models
                    if models and loud and not self.v_model.get().strip():
                        self.v_model.set(models[0])
                    lt = getattr(self, "l_test", None)
                    if getattr(self, "cb_model", None) is not None and self.cb_model.winfo_exists():
                        self.cb_model.configure(values=models)
                    if loud and lt is not None and lt.winfo_exists():
                        lt.configure(text=(f"Ollama has {len(models)} model{'s' if len(models) != 1 else ''}: "
                                           + ", ".join(models[:6]) + ("…" if len(models) > 6 else "")) if models else
                                     "No Ollama server answered there. Start Ollama, or use another endpoint.")
                    self.update_llm_label()
                elif kind == "llm_test":
                    lt = getattr(self, "l_test", None)
                    if lt is not None and lt.winfo_exists():
                        lt.configure(text=msg[2])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def finish(self, res: dw.Result):
        self.result = res
        self.s["last_report"] = str(res.html_path)
        save_settings(self.s)
        self.pb.configure(value=1000)
        c = res.counts(new_only=True)
        newtag = " new" if any(f.seen for f in res.findings) else ""
        self.l_counts.configure(state="normal")
        self.l_counts.delete("1.0", "end")
        for sev in ("high", "medium", "low"):
            self.l_counts.insert("end", f"{c[sev]} {sev}{newtag}", sev)
            if sev != "low":
                self.l_counts.insert("end", "   ")
        self.l_counts.configure(state="disabled")
        self.l_counts.pack(anchor="w", fill="x")
        tk_ = {}
        for f in res.findings:
            if f.category == "transparency":
                k = f.extra.get("kind", f.title)
                tk_[k] = tk_.get(k, 0) + 1
        plain = sum(1 for f in res.findings if f.category == "plain-search")
        st = res.stats
        lines = [f"Checked: {res.meta['scope']}."]
        if st.get("commits"):
            lines.append(f"{st['agent_commits']:,} of {st['commits']:,} commits were marked as agent work.")
        if st.get("transcripts") or st.get("chats"):
            flags = ", ".join(f"{n} {dw.lc_first(k)}" for k, _ in dw.TRANSPARENCY_KINDS for n in [tk_.get(k, 0)] if n)
            lines.append("Refusals and flags: " + (flags or "none") + ".")
        if plain:
            lines.append(f"Plain search: {plain} place{'s' if plain != 1 else ''} the checks didn't flag (listed in the report).")
        if st.get("second_opinions"):
            lines.append(f"Second opinions: {st['second_opinions']}.")
        for e in res.errors:
            lines.append(f"Note: {e}")
        self.l_detail.configure(text="\n".join(lines))
        self.l_detail.pack(anchor="w", pady=(2, 0))
        self.b_open.configure(state="normal")
        self.idle(f"Done. Report saved to {res.html_path.name}.")
        if self.v_open.get():
            self.open_report()

    def clear_results(self):
        self.l_counts.pack_forget()
        self.l_detail.pack_forget()

    def idle(self, text: str):
        self.say(text)
        self.b_run.configure(state="normal")
        self.b_cancel.configure(state="disabled")

    def open_report(self):
        p = Path(self.s.get("last_report", ""))
        if p.exists():
            webbrowser.open(p.as_uri())
        else:
            messagebox.showinfo(APP, "No report yet. Run an audit first.")

    def say(self, text: str):
        self.l_status.configure(text=dw.clip(text, 110))

    def logline(self, text: str):
        self.loglines.append(text.rstrip())
        del self.loglines[:-2000]
        if self.log is not None and self.log.winfo_exists():
            self.log.configure(state="normal")
            self.log.insert("end", text.rstrip() + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")

    def about(self):
        messagebox.showinfo(APP, f"Driftwatch {dw.VERSION}\n\nChecks AI agent work for silent changes, refusals and flags.\n"
                            "It reads your repos, Claude Code transcripts and chat export on this computer and never "
                            "goes online, except to a second-opinion endpoint you set.\n\n"
                            f"Free and open source (MIT).\n{REPO}")

    def on_close(self):
        save_settings(self.collect())
        self.cancel.set()
        self.root.destroy()


def demo_world() -> tuple[str, str, str]:
    """A made-up repo, Claude Code session and chat export for --demo (screenshots, trying it out)."""
    import tempfile
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here / "tests"))
    import fixtures  # noqa: E402  (tests/fixtures.py; not in the exe)
    # DRIFTWATCH_DEMO_DIR (the screenshots workflow sets it) lays it out like a real user folder.
    root = Path(os.environ.get("DRIFTWATCH_DEMO_DIR") or tempfile.mkdtemp(prefix="driftwatch-demo-"))
    root.mkdir(parents=True, exist_ok=True)
    repo = fixtures.make_repo(root / "code")
    cdir = fixtures.make_claude_dir(root, ".claude")
    chats = fixtures.make_chat_export(root, "Downloads")
    return str(repo), str(cdir), str(chats)


def grab(root: tk.Tk, path: str) -> None:
    """Save a picture of the window (Windows and macOS with Pillow; Linux with ImageMagick's import)."""
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import ImageGrab
        ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True).save(path)
    except Exception:  # noqa: BLE001
        subprocess.run(["import", "-window", root.winfo_id().__str__(), path], check=False)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["--cli"]:  # the exe doubles as the command line: Driftwatch.exe --cli --repos C:\code
        if sys.platform == "win32" and getattr(sys, "frozen", False):
            try:  # a windowed exe has no console of its own: borrow the one it was started from
                import ctypes
                if ctypes.windll.kernel32.AttachConsole(-1):
                    sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
                    sys.stderr = sys.stdout
            except Exception:  # noqa: BLE001
                pass
        sys.exit(dw.main(argv[1:]))
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Driftwatch.App")
        except Exception:  # noqa: BLE001
            pass
    if "--demo" in argv or "--selftest" in argv:
        os.environ.setdefault("DRIFTWATCH_HOME", str(Path(__import__("tempfile").mkdtemp(prefix="driftwatch-home-"))))
    root = tk.Tk()
    if "--screenshot" in argv:
        root.geometry("720x640+20+20")
    app = App(root)
    if "--selftest" in argv:  # CI: the window builds and closes
        root.after(800, root.destroy)
    if "--demo" in argv:
        repo, cdir, chats = demo_world()
        app.lst.delete(0, "end")
        app.lst.insert("end", repo)
        app.v_repos.set(True)
        app.v_sdir.set(cdir)
        app.v_sessions.set(True)
        app.v_cpath.set(chats)
        app.v_chats.set(True)
        app.v_new.set(False)
        app.v_open.set("--screenshot" not in argv)
        app.refresh_sessions_status()
        shot = argv[argv.index("--screenshot") + 1] if "--screenshot" in argv else None

        def after_run():
            if app.worker is None or app.worker.is_alive():
                root.after(300, after_run)
                return
            if shot:
                root.after(700, lambda: (grab(root, shot), root.destroy()))
        root.after(900, app.start)
        root.after(1500, after_run)
    root.mainloop()
    return 0


if __name__ == "__main__":
    main()
