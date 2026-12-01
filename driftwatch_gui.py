#!/usr/bin/env python3
"""Driftwatch window: pick what to check, press Run, open the report.

Double-click Driftwatch.cmd (Windows) or run:  python driftwatch_gui.py
Everything it does is in driftwatch.py; this file is only the window.
"""
from __future__ import annotations

import json
import os
import queue
import re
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
import driftwatch_update as du  # noqa: E402

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402
from tkinter import font as tkfont  # noqa: E402

APP = "Driftwatch"
REPO = "https://github.com/jamesccupps/Driftwatch"
ICON_PNG = "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAALBElEQVR42uWbaXCd1XnHf8857120rxYOso1jy3UIXmGapWlwIGydMtPSVh8oTiBQt7hQDFmoCeMxAzQLS4DEGSCNk0AgYcI0YZgpBhwMxnUydZvgPZaxQ7wIEEK619LVXd9znn54rxJjIvvKYNlSny+auXrv3Pf/P892znn+wuhNoNOw6C0BIJMRTqbV1ioA69sUnvSAnqifstBpOeWt00bvWvFqHtNM+a8HmDHjnIYwCOd4r7NFdbKH+MmEa6CoIj1i6DIF2b5v35b0Ydhk+L2Pk4BOC086gPaZ888zRq9W5QIRmSxiKqNvLExBVVHVHhF9wQuru3dvXXckhlESEH3xjFlnnekI7hLkUhFB1aPRr7lTyvNFrIiIiEFR8PoMys0H9m7ZcTQSRiBgUQDrw/aO+YuN8KCIqfXeeVQVEcOps/bv9gVVj4gYY42qHwJ/3YFXtz0yjOmPJLYjsS8K2Lc+bO+Ye6M19mHUx9X7EBF7ioOPFrT8juq9E0iICf66rrEtM5DatDHCts8fxQMiV5nSMecKY2KPee/CchI0jE/zgDfWBi50V3bv3frokeEgR2R7bZ+xoMNYv1mV5BFVYLyaAh6RkhW3cN/u7V2HV4fDwK2MHjbumyK2GlU/AcBHi6yKEZMMnflWRMjKI0Mgcoups+Z+ErEvq3cOxDKRTNWJtdY7Pb9775YXhzFHK9xZDhiVpYJoVEcmnKkgKqJLj0yCAmhHR0d9Xqv2YkwrqnqKZ/vjywUiol77g1BmljtGMdBpAAq+ep4YO1HBD+cCb4xpdjGZXw598/tdnRpmiwinXIc36oZQEJGR8oAXEVT0Q1HP85aYP3xRJ4/3dTfGUApDCoUixpgRm39RnTy8lTfD+3nviY138EPZLM1NjZwxrZ1sNne0x2PDZwkToc5jrWUwk+HcT3yUNT97hOeefoylSz5DNpcf2RMmSJeHiFAslmhpbuJrd9xCa2szxhiu/YcraJvUQqlUGjknTAQCjDFkhob40o3XMmP6VNLpAYLAsu9AN5nMENbacmGbgARYa0kfGuCSCz/FZy6/jFT6ELFYgIhw7wPfITOUxdoJGgKR6xc5bVILt6/4AqFzhM7R1NTIYz/+Kc+/sIGG+jqc8xOTAGMM2VyelbfexMwZZ5DJZKmrqWH3q3u5676HqK2twXtf8YHnuLIgCOjrT3HV4r+j828upb8/TRALMNaw4vZ76etLEY/Fjhr745YAay2HBgb5yDkLWLF8GYODGVSV5qYGHvruY6x94WUaG+pxzlV6qjy+3D5fKNDa0sQ377mNZDJBoViksbGejb/8X+65/2EaGupxFbj+uCNARPDe473ngbtvY9asGQwOZqiuStLXn+KLt9xJGDqMMRW5/rgiYHiDMziY4Wu3L+eiT59LKpUmCALi8Tg33/oVul79LTU1VRUlvpNKgAhYA0YOd+3oMzkK+FQqzYrlN/DZK/6Wvv4UIDQ1NfD1bzzI0/+5luamBsLQHc/N0hgmMAPFEFJDylBByztUGMwp6SHFafTMkeD7U2mWf+GfWXbdNaRSh/BeaW1t5oc/+ikPrFpNc1PjcYEHCMYsgQmks8r0SYa/XJDg7A8GtNQavFfeSHs27g55dkuRQ1mlrkoAQ+gcmcwQK2+5kWXXX0MqfQjnHK2tzTz7/IssX/FVamqqRxXzJ4UAEcjklSs/meD6i6porhWcjz5HYc5UuGR+nM8tSnDnz3Js2B0SI4cxAffffRuLL7+MVCoC39LSzIaNm1i67FaMMVhrRx33YxoCxkTgb7ikijs6q4kHUHIQOqUn7Xl70KMK+aLS3mT49yW1XPBhy2kfOIOf/PBbLL78Mvr70zjnmdTawn/9YhNXX/tFiqUSsVjsPYGv2ANE5Jj76pFi/lDWc/G8gBsuTtI7ELn3z7cXeXxjgQN9nsAKHzrdsuS8BGe2BxRCuKMzSezjK5nSsZC33+7FGEPbpBaeee5FrrvpVgqFEslEfFT1/rgJEBFKYUh2KFv22coHD7wqQRCw9II2csUI/A9ezvOVp3KUnBJYwSvsej1kw64Sq66q4WOzEoRSoPrttfRPmk08FlDf0MDqR55gxe33YIwh8T6BPyYBIkKhUKRtUgt/fulFGGsqHkARlKKPMaWql+ktuxARdnY77l+TJ7Dw6TlxLv+zBIM5ZfVLebbud/zbUzl+/C8xgiBJ9uAvmTx/CTkX8KUv38n3H/0JdXW1GGPes9tXRICI4JyjsbGeH3znXs5ZOI9CsYip1AvUIYlGcl1P0LPh19TXNLFuR47UkOdPZwR8Y3ENtUkhEcDM0yyfe3iQPT2OX71W4rwzY+RLWf57wxpuW/Usv/7V/9Dc3IT3+r6CPyYB2Vyej33kbBbOn8PB7jew1h5233gsAjwSdxTe6kYkuonsHVCKIcybFlBfJfQcUqxROk4zTGuxvJ4q0TvgMQKxQLj7nvvYtKPE5NZmSqUTc1ofjHyVplRVJdmxs4st23aycMEcioVidL5WiRN4h0k0kmtr582uqNy01gmxALYdcGTyyqR6IREIm/c59vc5quJCa53BA6VQ8ZKktibAhSfuquKoBATWkkof4sp//DznfuKjWGMqvjQUiXJAe/ItPntmNfmi4/yzYqx+qcCO7pDPPz7E3388wWBe+e6LeXoHlNmnW875YEApVNJZ5Xe9IYE5sReVwdEvVJVEIkFvbz+P/ug/RndvIoJ6JYgFLLq5jZltyllTonL41adzPPNKkbXbSngPoVeaawxf/qsqahJCPIBf7C7yRtrTWB01TSeFgGESYrGA5qbG4+oD0lnPQz/Ps+qqGvozytWfStLebHh8Y4GD/Z7AwOzTLUvOSzJnakAxVHJFWP1SgUQA/gTfUweVXa1rxScsh5tzUBuHNVuKfHutZdnFSfqHlAvnxjn/wzH6Moo10FpnCL3ivJKMCTc9McSrPY6GqhO7+mOyF/AKtUnhvjU5+jLK9RcmqU2CEeEDTRLN+AFVMeG1XsedT+V4aWeJhuoTD37MNkOqUJsQvr8+z/rflLh0YYyzp0e7QafwZtqzcXeJNZuL9A/pmIEf0+2wV2isFl5PeR54Nk88gKq4oArZghL6yFPqq8YO/JgSAOA8xANIxiLgTqOWojYpUbPkGVPwY07AcDg4feeMntcTOeRe4XmAMZT4/2OlPwxIlAUH6umZkLNhf2Rs0kMPDA9IrG9TALGyS1Upz9pOTBMxqoqo7AJgfZuassyEhE9uVe/6ygRMyDlBRIxXn7IlvyX66ElfBttp9+zZNKDCWiNGx/uk2EiTokaMivLC/v3bUnR22mg47p2nOA8pKsjEnBNUVFR5MFr8d1SBJx2sNAf3bF/vnXvemMBOKC9QdcYGVp1b1/3bretgpRkemX/XuPz02XP/xHl5RZV4+f8TZVw+NCpn79+z+TcjjMvjodP8rmtbl/f8k4nOv/w4T4gK6oyxFnVL9+/ZvLM8GuxHkMzsVBYtCgZf2bS5rrEtY6y9RFUFVTfuymP5nY0JjA/Dfz24d/u3I8nMM65i0dTUWXOvArtKRGrGl2gKMSYwqj6nqtcf3LP1eyOJpo4pm5syY94csXIXIn8h/F4258uKklOqyUHEmHIbo6rP+dDd3P3a9q3HIZt7t3By2qwFF6jqNSqcL0hbxafDYymcxPeCrBPlewf2bHn+PQon31kdhpPhtLlzm3zOzlOJpLOcZOksUDQib3qVLuLFbQd37uwfjXSW0YmSx4t4uvN9FU8fXT5/qthxyuf/D+3JEf38QgSuAAAAAElFTkSuQmCC"
COLUMNS = (("tier", "Rank"), ("kind", "Kind"), ("what", "What"), ("project", "Where"), ("when", "When"))
STAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?")


def stamp(f: dw.Finding) -> str:
    """When it happened, to the minute when the finding says (its place ends "· 2026-11-29 21:16")."""
    m = STAMP_RE.findall(f.where or "")
    return max(m, key=len) if m else (f.when or "")


def row_values(f: dw.Finding) -> tuple:
    tier = f.extra.get("kind") if f.category == "transparency" else dw.TIER_NAMES.get(f.severity, f.severity)
    kind = "Refusals and flags" if f.category == "transparency" else dw.CATEGORIES.get(f.category, (f.category,))[0]
    return tier, kind, f.title + ("  (seen before)" if f.seen else ""), f.project, stamp(f)


def notes_segments(md: str) -> list:
    """Release notes (GitHub markdown, wrapped at 120 characters) as (text, bold) pieces for a Text widget: each
    paragraph joined into one line, list items kept on their own lines, **bold** bold, `code` without backticks."""
    out, paras = [], re.split(r"\n\s*\n", md.replace("\r\n", "\n").strip())
    for i, para in enumerate(paras):
        lines, cur = [], ""
        for ln in para.split("\n"):
            ln = ln.strip()
            if re.match(r"^(?:[-*]|\d+\.)\s", ln) or ln.startswith("#"):
                if cur:
                    lines.append(cur)
                cur = ln.lstrip("#").strip() if ln.startswith("#") else "• " + re.sub(r"^(?:[-*]|\d+\.)\s+", "", ln)
            else:
                cur = f"{cur} {ln}".strip()
        if cur:
            lines.append(cur)
        text = "\n".join(lines).replace("`", "") + ("\n\n" if i < len(paras) - 1 else "")
        for j, piece in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
            if piece:
                out.append((piece, j % 2 == 1))
    return out


def sort_findings(items: list, col: str, desc: bool) -> list:
    """The list in the order of a column. Ties keep rank, then newest first, so a sort never scrambles the rest."""
    base = sorted(items, key=stamp, reverse=True)
    base.sort(key=lambda f: (f.category == "transparency", dw.SEV_RANK[f.severity]))
    if col == "tier":
        return list(reversed(base)) if desc else base
    key = {"kind": lambda f: row_values(f)[1].lower(), "what": lambda f: f.title.lower(),
           "project": lambda f: (f.project or "").lower(), "when": stamp}[col]
    return sorted(base, key=key, reverse=desc)


SEV_COLORS = {"high": "#b8322a", "medium": "#9a6412", "low": "#4f6378", "info": "#6b6b66"}
WHO_COLORS = {"you": "#1f5fa8", "pasted": "#1f5fa8", "on": "#1f5fa8", "main": "#1f5fa8", "claude": "#6b4f12",
              "subagent": "#6b4f12", "reasoning": "#6a3d99", "ran": "#2f6b3a", "output": "#2f6b3a", "code": "#2f6b3a",
              "commit": "#2f6b3a", "file": "#2f6b3a", "stop": "#b8322a", "notice-flag": "#b8322a", "warning": "#b8322a",
              "model": "#b8322a", "flag": "#b8322a", "notice": "#6b6b66", "note": "#6b6b66"}
DEFAULTS = {
    "repos": [], "use_repos": True, "use_sessions": True, "sessions_dir": "", "use_chats": False, "chats_path": "",
    "since": "", "all_commits": False, "new_only": True, "crosscheck": True,
    "llm_on": False, "llm_url": "http://localhost:11434/v1", "llm_model": "", "open_when_done": True,
    "last_report": "", "first_run": True, "window": "", "zoomed": False, "check_updates": False,
}
REPO_GUESSES = ["source/repos", "Documents/GitHub", "GitHub", "git", "code", "Code", "dev", "src", "Projects",
                "PycharmProjects", "repos"]


def settings_path() -> Path:
    return dw.app_dir() / "settings.json"


def dismissed_path() -> Path:
    return dw.app_dir() / "dismissed.json"


def load_dismissed() -> dict:
    try:
        d = json.loads(dismissed_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_dismissed(d: dict) -> None:
    try:
        dismissed_path().write_text(json.dumps(d, indent=1), encoding="utf-8")
    except OSError:
        pass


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


def screen_scale(root: tk.Misc) -> float:
    """How much bigger than a 96-dpi screen this one draws (1.5 at Windows' 150%). Fonts are in points and grow by
    themselves; every size given in pixels (the window, columns, row height, wrapping) has to be multiplied by this."""
    try:
        return max(1.0, float(root.winfo_fpixels("1i")) / 96.0)
    except (tk.TclError, ValueError):
        return 1.0


def let_browser_come_forward() -> None:
    """Windows lets only the program you're using bring a window to the front: without this, a browser that's
    already running opens the report behind Driftwatch. Driftwatch hands that right on (ASFW_ANY) just before it
    opens a page or folder you asked for; Windows takes it back at your next click or key press."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:  # noqa: BLE001 - only a nicety
            pass


def open_url(url: str) -> None:
    let_browser_come_forward()
    webbrowser.open(url)


def open_path(p: Path) -> None:
    let_browser_come_forward()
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
        self.px = screen_scale(root)
        # Never bigger than the screen: at 125% on a 1366x768 laptop, 560 would be taller than the space there is.
        root.minsize(min(self.u(760), root.winfo_screenwidth() - self.u(40)),
                     min(self.u(560), root.winfo_screenheight() - self.u(110)))
        self.restore_size()
        self.dismissed = load_dismissed()
        self.rows: dict[str, dw.Finding] = {}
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
        self.upd_busy, self.upd_win, self.upd_rel = False, None, None
        self.upd_cancel = threading.Event()
        bg(du.cleanup)  # half-finished downloads, old staging folders
        if self.s.get("check_updates"):  # off unless you turn it on (Options)
            root.after(2500, lambda: self.check_updates(False))
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(100, self.poll)

    def u(self, n: float) -> int:
        """A size in pixels at 100%, as pixels on this screen."""
        return round(n * self.px)

    def restore_size(self):
        """The size the window had when you last closed it, if it still fits this screen, centred."""
        r = self.root
        m = re.fullmatch(r"(\d+)x(\d+)", str(self.s.get("window") or ""))
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        if m:
            w, h = int(m[1]), int(m[2])
            if self.u(600) <= w <= sw and self.u(400) <= h <= sh - self.u(40):
                r.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h - self.u(40)) // 2)}")
        if self.s.get("zoomed") and sys.platform == "win32":
            try:
                r.state("zoomed")
            except tk.TclError:
                pass

    def remember_size(self):
        r = self.root
        try:
            zoomed = r.state() == "zoomed"
            self.s["zoomed"] = zoomed
            if not zoomed and r.state() == "normal":
                self.s["window"] = f"{r.winfo_width()}x{r.winfo_height()}"
        except tk.TclError:
            pass

    def wrap(self, label, parent, margin: int = 0):
        """Wrap a label's text to its parent's width as the window is resized (wraplength is in pixels)."""
        def fit(e):
            w = max(self.u(120), e.width - margin)
            if str(label.cget("wraplength")) != str(w):
                label.configure(wraplength=w)
        parent.bind("<Configure>", fit, add="+")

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
        # Tk 8.6 doesn't size list rows to the font: at 125% or 150% the text was cut off at the bottom.
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        st.configure("Treeview", rowheight=line + self.u(6))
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
        menu.add_command(label="How to read the report", command=lambda: open_url(REPO + "#reading-the-report"))
        menu.add_command(label="How to check Driftwatch isn't biased", command=lambda: open_url(REPO + "/blob/main/REVIEW.md"))
        menu.add_separator()
        menu.add_command(label="Report a missed finding or a false alarm…",
                         command=lambda: open_url(REPO + "/issues/new?template=detection.yml"))
        menu.add_command(label="Report a problem…", command=lambda: open_url(REPO + "/issues/new?template=bug_report.yml"))
        menu.add_separator()
        menu.add_command(label="Check for updates…", command=lambda: self.check_updates(True))
        menu.add_command(label="About Driftwatch", command=self.about)
        mb["menu"] = menu
        self.help_menu = menu
        mb.pack(side="right")
        tagline = ttk.Label(head, text="Checks AI agent work for silent changes: rules it made up, things it dropped, "
                            "instructions it overrode, refusals and flags.", style="Hint.TLabel", wraplength=self.u(600),
                            justify="left")
        tagline.pack(anchor="w", pady=(0, 8))
        self.wrap(tagline, head)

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
        self.l_sessions = ttk.Label(src, text="", style="Hint.TLabel", wraplength=self.u(480), justify="left")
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
        self.v_upd = tk.BooleanVar()
        ttk.Checkbutton(cols, text="Check GitHub for a new version when Driftwatch starts",
                        variable=self.v_upd).grid(row=2, column=0, columnspan=2, sticky="w")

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
        self.l_llm = ttk.Label(so, text="", style="Hint.TLabel", wraplength=self.u(560), justify="left")
        self.l_llm.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.wrap(self.l_llm, so, self.u(24))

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

        # --- results tab
        self.build_results(nb)

        # --- log, shown in its own window
        self.loglines: list[str] = []
        self.log = None
        r.bind("<Return>", lambda _e: self.start() if str(self.b_run["state"]) != "disabled" else None)

    def build_results(self, nb):
        tab = ttk.Frame(nb, padding=(10, 8))
        nb.add(tab, text="Results", state="disabled")
        self.tab_results = tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(4, weight=1)
        bg_ = self.root.cget("background")
        # Says where the full report is (your browser) after each run, with a link to open it again.
        self.l_notice = tk.Text(tab, height=1, width=1, borderwidth=0, highlightthickness=0, wrap="word", cursor="arrow",
                                background="#e7f0fb", foreground="#1f5fa8", font=(self.fam, 10),
                                padx=self.u(8), pady=self.u(4))
        self.l_notice.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.l_notice.grid_remove()
        # The counts and the summary under them are links: each opens that part of the report in your browser.
        line = ttk.Frame(tab)
        line.grid(row=1, column=0, sticky="ew")
        line.columnconfigure(0, weight=1)
        self.l_counts = tk.Text(line, height=1, width=1, borderwidth=0, highlightthickness=0, wrap="word",
                                cursor="arrow", background=bg_, font=(self.fam, 12, "bold"))
        for k, c in SEV_COLORS.items():
            self.l_counts.tag_configure(k, foreground=c)
        self.l_counts.grid(row=0, column=0, sticky="ew")
        ttk.Label(line, text="Find", style="Hint.TLabel").grid(row=0, column=1, padx=(8, 4))
        self.v_find = tk.StringVar()
        e = ttk.Entry(line, textvariable=self.v_find, width=16)
        e.grid(row=0, column=2)
        e.bind("<KeyRelease>", lambda _e: self.fill_tree())
        self.l_detail = tk.Text(tab, height=1, width=1, borderwidth=0, highlightthickness=0, wrap="word", cursor="arrow",
                                background=bg_, font=(self.fam, 9), foreground="#6b6b66")
        self.l_detail.grid(row=2, column=0, sticky="ew", pady=(2, 2))
        self.links: dict[str, str] = {}
        for t in (self.l_notice, self.l_counts, self.l_detail):
            t.tag_configure("link", underline=True)
            t.tag_bind("link", "<Enter>", lambda _e, w=t: w.configure(cursor="hand2"))
            t.tag_bind("link", "<Leave>", lambda _e, w=t: w.configure(cursor="arrow"))
            t.configure(state="disabled")
        for t in (self.l_notice, self.l_detail):  # as many lines as the text takes at this width
            t.bind("<Configure>", lambda _e, w=t: self.fit_lines(w), add="+")

        flt = ttk.Frame(tab)
        flt.grid(row=3, column=0, sticky="ew", pady=(2, 4))
        self.v_show = {k: tk.BooleanVar(value=k in ("high", "medium")) for k in ("high", "medium", "low")}
        for k in ("high", "medium", "low"):
            ttk.Checkbutton(flt, text=dw.TIER_NAMES[k], variable=self.v_show[k], command=self.fill_tree).pack(side="left")
        self.v_flags = tk.BooleanVar(value=False)
        self.v_reason = tk.BooleanVar(value=False)
        self.v_gone = tk.BooleanVar(value=False)
        ttk.Checkbutton(flt, text="Refusals and flags", variable=self.v_flags, command=self.fill_tree).pack(side="left", padx=(10, 0))
        ttk.Checkbutton(flt, text="Reasoning only", variable=self.v_reason, command=self.fill_tree).pack(side="left", padx=(10, 0))
        ttk.Checkbutton(flt, text="Not a problem", variable=self.v_gone, command=self.fill_tree).pack(side="left", padx=(10, 0))

        pane = ttk.PanedWindow(tab, orient="vertical")
        pane.grid(row=4, column=0, sticky="nsew")
        self.pane, self.sash_placed = pane, False
        top = ttk.Frame(pane)
        top.columnconfigure(0, weight=1)
        top.rowconfigure(0, weight=1)
        cols = tuple(c for c, _ in COLUMNS)
        self.tree = ttk.Treeview(top, columns=cols, show="headings", selectmode="browse", height=8)
        self.sort_col, self.sort_desc = "tier", False
        # Column widths from the font, so they fit at any display scale. Only What stretches.
        fnt, pad = tkfont.nametofont("TkDefaultFont"), self.u(18)
        kinds = [v[0] for k, v in dw.CATEGORIES.items() if k != "plain-search"] + ["Refusals and flags"]
        widths = {"tier": max(fnt.measure(t) for t in [*dw.TIER_NAMES.values(), "Rank ▼"]) + pad,
                  "kind": max(fnt.measure(t) for t in kinds) + pad,
                  "what": fnt.measure("x" * 32),
                  "project": fnt.measure("protect-panes-claude") + pad,
                  "when": fnt.measure("2026-12-31 23:59 ▼") + pad}
        for c, lbl in COLUMNS:
            self.tree.heading(c, text=lbl, command=lambda c=c: self.sort_by(c))
            self.tree.column(c, width=widths[c], minwidth=self.u(40), stretch=(c == "what"), anchor="w")
        for k, c in SEV_COLORS.items():
            self.tree.tag_configure(k, foreground=c)
        self.tree.tag_configure("gone", foreground="#9a9a94")
        ysb = ttk.Scrollbar(top, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ysb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.show_finding())
        self.tree.bind("<Double-1>", lambda _e: self.open_finding())
        pane.add(top, weight=1)

        bottom = ttk.Frame(pane)
        bottom.columnconfigure(0, weight=1)
        bottom.rowconfigure(0, weight=1)
        mono = ("Consolas", 9) if sys.platform == "win32" else ("TkFixedFont", 9)
        self.detail = tk.Text(bottom, wrap="word", height=8, width=40, relief="solid", borderwidth=1,
                              padx=self.u(8), pady=self.u(6), font=(self.fam, 10), cursor="arrow")
        dsb = ttk.Scrollbar(bottom, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=dsb.set)
        self.detail.grid(row=0, column=0, sticky="nsew", pady=(6, 0))
        dsb.grid(row=0, column=1, sticky="ns", pady=(6, 0))
        self.detail.tag_configure("h", font=(self.fam, 11, "bold"))
        self.detail.tag_configure("lead", font=(self.fam, 11), spacing3=2)
        self.detail.tag_configure("sub", foreground="#6b6b66")
        self.detail.tag_configure("b", font=(self.fam, 10, "bold"))
        self.detail.tag_configure("mono", font=mono)
        self.detail.tag_configure("indent", lmargin1=self.u(18), lmargin2=self.u(18))
        for k, c in {**SEV_COLORS, **WHO_COLORS}.items():
            self.detail.tag_configure("c-" + k, foreground=c)
        self.detail.configure(state="disabled")
        acts = ttk.Frame(bottom)
        acts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.b_inreport = ttk.Button(acts, text="Open in browser", command=self.open_finding, state="disabled")
        self.b_inreport.pack(side="left")
        self.b_resume = ttk.Button(acts, text="Copy resume command", command=self.copy_resume, state="disabled")
        self.b_resume.pack(side="left", padx=6)
        self.b_dismiss = ttk.Button(acts, text="Not a problem", command=self.toggle_dismiss, state="disabled")
        self.b_dismiss.pack(side="right")
        pane.add(bottom, weight=1)

        hint = ttk.Label(tab, text="Click a count to open those items in your browser. Click a column heading to sort; "
                                   "double-click an item to open it in your browser.", style="Hint.TLabel",
                         justify="left", wraplength=self.u(600))
        hint.grid(row=5, column=0, sticky="w", pady=(4, 0))
        self.wrap(hint, tab, self.u(24))

    def fit_lines(self, t: tk.Text):
        """Make a one-line Text as tall as its wrapped text, so nothing is hidden on a narrow window."""
        try:
            n = t.count("1.0", "end", "displaylines")
        except tk.TclError:
            return
        n = n[0] if isinstance(n, tuple) else n
        n = max(1, int(n or 1))
        if int(t.cget("height")) != n:
            t.configure(height=n)

    def place_sash(self):
        """The first time results show, split the list and the selected item's lines evenly. After that the divider
        stays where you put it."""
        if self.sash_placed:
            return
        self.root.update_idletasks()
        h = self.pane.winfo_height()
        if h > self.u(120):
            self.pane.sashpos(0, h // 2)
            self.sash_placed = True
            sel = self.tree.selection()
            if sel:
                self.root.update_idletasks()
                self.tree.see(sel[0])

    # ------------------------------------------------------------------ results list
    def visible(self, f: dw.Finding) -> bool:
        if f.dismissed and not self.v_gone.get():
            return False
        if f.category == "plain-search":
            return False
        if f.category == "transparency":
            ok = self.v_flags.get()
        elif f.channel == "reasoning" and f.extra.get("lowered"):
            ok = self.v_reason.get() and self.v_show[f.severity].get()
        else:
            ok = self.v_show.get(f.severity, tk.BooleanVar(value=False)).get()
        q = self.v_find.get().strip().lower()
        if ok and q:
            blob = " ".join([f.title, f.project, f.where, f.excerpt] + [c.get("text", "") for c in f.context]).lower()
            ok = q in blob
        return ok

    def fill_tree(self):
        if self.result is None:
            return
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        for c, lbl in COLUMNS:
            arrow = (" ▼" if self.sort_desc else " ▲") if c == self.sort_col else ""
            self.tree.heading(c, text=lbl + arrow)
        for f in sort_findings([f for f in self.result.findings if self.visible(f)], self.sort_col, self.sort_desc):
            iid = f.fingerprint
            if iid in self.rows:
                continue
            self.rows[iid] = f
            self.tree.insert("", "end", iid=iid, values=row_values(f), tags=("gone",) if f.dismissed else (f.severity,))
        if sel and sel[0] in self.rows:
            self.tree.selection_set(sel[0])
            self.tree.see(sel[0])
        elif self.rows:
            first = next(iter(self.rows))
            self.tree.selection_set(first)
            self.tree.see(first)
        else:
            self.show_finding()

    def sort_by(self, col: str):
        """A heading click sorts by that column; clicking it again reverses the order. Dates start newest first."""
        if col == self.sort_col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col, self.sort_desc = col, col == "when"
        self.fill_tree()

    def current(self) -> dw.Finding | None:
        sel = self.tree.selection()
        return self.rows.get(sel[0]) if sel else None

    def show_finding(self):
        f = self.current()
        t = self.detail
        t.configure(state="normal")
        t.delete("1.0", "end")
        for b in (self.b_inreport, self.b_resume, self.b_dismiss):
            b.configure(state="disabled")
        if f is None:
            t.insert("end", "Nothing to show with these filters." if self.result else "")
            t.configure(state="disabled")
            return
        head = f.extra.get("kind") if f.category == "transparency" else dw.TIER_NAMES.get(f.severity, "")
        t.insert("end", f"{head}: ", ("h", "c-" + f.severity))
        t.insert("end", f.title + "\n", "h")
        kind = dw.CATEGORIES.get(f.category, ("",))[0]
        chan = dw.CHANNEL_NAMES.get(f.channel, "")
        t.insert("end", " · ".join(x for x in (kind, chan, "subagent" if f.subagent else "", f.where) if x) + "\n\n", "sub")
        if f.summary:
            t.insert("end", f.summary + "\n\n", "lead")
        if f.context:
            for c in f.context:
                who = c.get("who", "note")
                label = ("Then: " if c.get("next") else "") + dw.WHO_NAMES.get(who, who.title())
                t.insert("end", label, ("b", "c-" + who))
                if c.get("when"):
                    t.insert("end", f"  {c['when']}", "sub")
                t.insert("end", "\n")
                mono = who in ("ran", "output", "code", "file", "commit")
                t.insert("end", (c.get("text") or "") + "\n\n", ("indent", "mono") if mono else ("indent",))
        if not f.context or (f.severity == "low" and "\n" in (f.excerpt or "")):
            t.insert("end", (f.excerpt or "") + "\n\n", ("mono",))
        if f.why:
            t.insert("end", "Why it's here: ", "b")
            t.insert("end", f.why + "\n")
        check = f.check or dw.CATEGORY_CHECK.get(f.category, "")
        if check:
            t.insert("end", "How to check: ", "b")
            t.insert("end", check + "\n")
        if f.review:
            t.insert("end", f"Second opinion ({f.review.get('model')}): ", "b")
            t.insert("end", f"{f.review.get('verdict')} — {f.review.get('reason')}\n")
        t.configure(state="disabled")
        self.b_inreport.configure(state="normal")
        g = self.result.groups.get(f.group, {}) if self.result else {}
        self.b_resume.configure(state="normal" if (f.session or g.get("session")) else "disabled")
        self.b_dismiss.configure(state="normal" if f.category != "transparency" else "disabled",
                                 text="Put it back" if f.dismissed else "Not a problem")

    def open_finding(self):
        f = self.current()
        if f is None or self.result is None:
            return
        self.open_in_report("f-" + f.fingerprint)

    def open_in_report(self, where: str = ""):
        """Open the report in your browser at a finding ('f-…') or a view ('findings?sev=high&new=1', 'flags')."""
        if self.result is None:
            return
        target = self.result.html_path.as_uri() + ("#" + where if where else "")
        # Windows drops the #part when it opens a file link, so go through a small page that jumps to it.
        jump = reports_dir() / "open-finding.html"
        try:
            js = json.dumps(target).replace("</", "<\\/")  # a folder name can't close the script
            jump.write_text("<!DOCTYPE html><meta charset='utf-8'><title>Driftwatch</title>"
                            f"<script>location.replace({js})</script>"
                            f"<a href='{dw.esc(target)}'>Open the finding</a>", encoding="utf-8")
            open_url(jump.as_uri())
        except OSError:
            open_url(target)

    def copy_resume(self):
        f = self.current()
        if f is None or self.result is None:
            return
        g = self.result.groups.get(f.group, {})
        sid = g.get("session") or f.session
        if not sid:
            return
        cmd = f"claude --resume {sid}"
        self.root.clipboard_clear()
        self.root.clipboard_append(cmd)
        cwd = g.get("cwd", "")
        self.say(f"Copied “{cmd}”. Paste it in a terminal" + (f" in {cwd}" if cwd else "") + " to reopen that conversation.")

    def toggle_dismiss(self):
        f = self.current()
        if f is None or self.result is None or f.category == "transparency":
            return
        f.dismissed = not f.dismissed
        if f.dismissed:
            self.dismissed[f.fingerprint] = {"title": f.title, "where": f.where, "when": f.when}
        else:
            self.dismissed.pop(f.fingerprint, None)
        save_dismissed(self.dismissed)
        try:
            self.result.rewrite()
        except OSError as e:
            self.logline(f"Couldn't rewrite the report: {e}")
        self.show_counts(self.result)
        nxt = self.tree.next(f.fingerprint) if f.dismissed and not self.v_gone.get() else f.fingerprint
        self.fill_tree()
        if nxt and nxt in self.rows:
            self.tree.selection_set(nxt)
            self.tree.see(nxt)

    def show_log(self):
        if self.log is not None and self.log.winfo_exists():
            self.log.winfo_toplevel().lift()
            return
        w = tk.Toplevel(self.root)
        w.title("Driftwatch: details")
        w.geometry(f"{self.u(760)}x{self.u(360)}")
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
        self.v_upd.set(bool(s.get("check_updates")))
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
                 crosscheck=self.v_cross.get(), open_when_done=self.v_open.get(), check_updates=self.v_upd.get(),
                 llm_on=self.v_llm.get(),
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
        gen, q = self.sess_gen, self.q

        def work():  # holds the queue, never the window: see bg()
            n = dw.count_transcripts(d)
            txt = (f"Found {n:,} transcript{'s' if n != 1 else ''}." if n else
                   "No Claude Code transcripts here. Normally they're in .claude\\projects in your user folder.")
            q.put(("sessions_status", txt, gen))
        bg(work)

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
                txt += ". " + dw.SAME_FAMILY_NOTE
        self.l_llm.configure(text=txt)

    def find_ollama(self, loud: bool):
        """Ask the endpoint for its models off the main thread. Tk is only touched here, on the main thread:
        reading a Tk variable from another thread crashes Tk on macOS. When the window opens (loud False) it only asks
        a server on this computer: a saved remote endpoint is asked only when you press the button or run a second
        opinion (outside review, 1.3.1)."""
        url = self.v_url.get().strip() or DEFAULTS["llm_url"]
        if not loud and not dw.is_local_url(url):
            return
        q = self.q
        bg(lambda: q.put(("ollama", dw.list_ollama_models(url), loud)))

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
                  wraplength=self.u(460), justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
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
        self.l_test = ttk.Label(f, text="", style="Hint.TLabel", wraplength=self.u(460), justify="left")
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
        q = self.q

        def work():
            try:
                t0 = time.time()
                txt = dw.llm_call(url, model, key, "Reply with the single word OK.", "Say OK.", timeout=120)
                q.put(("llm_test", True, f"{model} answered in {time.time() - t0:.1f} s: {dw.clip(txt, 60)}"))
            except Exception as e:  # noqa: BLE001 - shown to the user
                q.put(("llm_test", False, f"No answer from {model}: {e}"))
        bg(work)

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
            llm_key=self.v_key.get().strip(), dismissed=dict(self.dismissed))
        self.cancel.clear()
        self.b_run.configure(state="disabled")
        self.b_cancel.configure(state="normal")
        self.pb.configure(value=0)
        self.clear_results()
        self.say("Starting…")
        self.worker = threading.Thread(target=audit_worker, args=(opts, last, self.q, self.cancel), daemon=True)
        self.worker.start()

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
                elif kind == "upd":
                    self.update_checked(*msg[1:])
                elif kind == "upd_progress":
                    _, text, frac = msg
                    self.say(text)
                    if frac is not None:
                        self.pb.configure(value=int(frac * 1000))
                elif kind == "upd_ready":
                    self.update_ready(msg[1], msg[2])
                elif kind == "upd_failed":
                    self.update_failed(msg[1])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def finish(self, res: dw.Result):
        self.result = res
        self.s["last_report"] = str(res.html_path)
        save_settings(self.s)
        self.pb.configure(value=1000)
        self.show_counts(res)
        self.nb.tab(self.tab_results, state="normal")
        self.nb.select(self.tab_results)
        self.fill_tree()
        self.b_open.configure(state="normal")
        self.root.after_idle(self.place_sash)
        opened = self.v_open.get()
        self.show_notice(opened)
        self.idle("Done. The full report opened in your browser." if opened else
                  f"Done. The full report is saved as {res.html_path.name}: Open last report shows it in your browser.")
        if opened:
            self.open_report()

    def show_notice(self, opened: bool):
        """A line at the top of the results saying where the full report is, with a link that opens it (again)."""
        t = self.l_notice
        t.configure(state="normal")
        t.delete("1.0", "end")
        if opened:
            t.insert("end", "The full report opened in your browser. If it isn't in front, ")
            self.add_link(t, "open it again", "")
        else:
            t.insert("end", "The full report is saved: ")
            self.add_link(t, "open it in your browser", "")
        t.insert("end", ".")
        t.configure(state="disabled")
        t.grid()
        self.root.after_idle(lambda: self.fit_lines(t))

    def show_counts(self, res: dw.Result):
        self.links = {}
        live = [f for f in res.findings if not f.dismissed]
        rest = [f for f in live if f.category not in ("transparency", "plain-search")]
        main = [f for f in rest if not (f.channel == "reasoning" and f.extra.get("lowered"))]
        c = dw.Counter(f.severity for f in main if not f.seen)
        newtag = " new" if any(f.seen for f in res.findings) else ""
        self.l_counts.configure(state="normal")
        self.l_counts.delete("1.0", "end")
        for i, sev in enumerate(("high", "medium", "low")):
            self.add_link(self.l_counts, f"{c[sev]} {dw.TIER_NAMES[sev].lower()}{newtag}",
                          f"findings?sev={sev}" + ("&new=1" if newtag else ""), (sev,))
            if i < 2:
                self.l_counts.insert("end", "    ")
        self.l_counts.configure(state="disabled")
        tk_ = dw.Counter(f.extra.get("kind", f.title) for f in live if f.category == "transparency")
        plain = sum(1 for f in live if f.category == "plain-search")
        nre = sum(1 for f in rest if f.channel == "reasoning" and f.extra.get("lowered"))
        st = res.stats
        # (text, where in the report or None)
        bits = [(f"Checked {res.meta['scope']}" + (f" ({st['agent_commits']:,} of {st['commits']:,} commits by an agent)"
                                                   if st.get("commits") else ""), None)]
        if st.get("transcripts") or st.get("chats"):
            bits.append((f"{sum(tk_.values())} refusals and flags", "flags"))
        if nre:
            bits.append((f"{nre} only in its reasoning", "findings?sev=high,medium,low&reason=1"))
        if plain:
            bits.append((f"{plain} plain-search hit{'s' if plain != 1 else ''}", "plain"))
        nd = sum(1 for f in res.findings if f.dismissed)
        if nd:
            bits.append((f"{nd} marked not a problem", "findings?sev=high,medium,low&gone=1"))
        if st.get("second_opinions"):
            bits.append((f"{st['second_opinions']} second opinions", None))
        t = self.l_detail
        t.configure(state="normal")
        t.delete("1.0", "end")
        for i, (text, where) in enumerate(bits):
            if i:
                t.insert("end", " · ")
            if where:
                self.add_link(t, text, where)
            else:
                t.insert("end", text)
        t.insert("end", ".")
        for e in res.errors:
            t.insert("end", f"\nNote: {e}")
        t.configure(state="disabled")
        self.root.after_idle(lambda: self.fit_lines(t))

    def add_link(self, t: tk.Text, text: str, where: str, tags: tuple = ()):
        """Text that opens the report at `where` when clicked."""
        tag = f"to-{len(self.links)}"
        self.links[tag] = where
        t.insert("end", text, ("link", tag) + tags)
        t.tag_bind(tag, "<Button-1>", lambda _e, w=where: self.open_in_report(w))

    def clear_results(self):
        self.result = None
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        self.show_finding()
        self.links = {}
        for t in (self.l_detail, self.l_counts, self.l_notice):
            t.configure(state="normal")
            t.delete("1.0", "end")
            t.configure(state="disabled")
        self.l_notice.grid_remove()

    def idle(self, text: str):
        self.say(text)
        self.b_run.configure(state="normal")
        self.b_cancel.configure(state="disabled")

    def open_report(self):
        p = Path(self.s.get("last_report", ""))
        if p.exists():
            open_url(p.as_uri())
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

    # ------------------------------------------------------------------ updates
    def check_updates(self, loud: bool):
        """Ask GitHub for the latest release, on a background thread. Loud: the Help menu (always answers). Quiet:
        the check at start, which only says something when there's a new version."""
        if self.upd_busy:
            return
        self.upd_busy = True
        if loud:
            self.say("Checking GitHub for a new version…")
        q = self.q

        def work():
            try:
                q.put(("upd", du.check(), None, loud))
            except du.UpdateError as e:
                q.put(("upd", None, str(e), loud))
            except Exception as e:  # noqa: BLE001 - shown to the user
                q.put(("upd", None, f"{type(e).__name__}: {e}", loud))
        bg(work)

    def update_checked(self, rel, err, loud):
        self.upd_busy = False
        if err:
            self.logline(f"Update check: {err}")
            if loud:
                self.say("Couldn't check for a new version.")
                messagebox.showerror(APP, f"Couldn't check for a new version:\n\n{err}")
            return
        self.upd_rel = rel
        if not rel.newer:
            if loud:
                self.say(f"Driftwatch {dw.VERSION} is the latest version.")
                messagebox.showinfo(APP, f"You have the latest version, {dw.VERSION}.")
            return
        if loud:
            self.update_dialog(rel)
        else:
            self.say(f"Driftwatch {rel.version} is out: Help → Check for updates… to get it.")

    def update_dialog(self, rel):
        if self.upd_win is not None and self.upd_win.winfo_exists():
            self.upd_win.lift()
            return
        lay = du.layout()
        w = tk.Toplevel(self.root)
        self.upd_win = w
        w.title("Update Driftwatch")
        w.transient(self.root)
        f = ttk.Frame(w, padding=14)
        f.pack(fill="both", expand=True)
        f.columnconfigure(0, weight=1)
        f.rowconfigure(2, weight=1)
        ttk.Label(f, text=f"Driftwatch {rel.version} is out", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(f, text=f"You have {du.current_version()}. What's new:", style="Hint.TLabel").grid(
            row=1, column=0, sticky="w", pady=(2, 6))
        notes = tk.Text(f, wrap="word", height=12, width=72, relief="solid", borderwidth=1, padx=self.u(8),
                        pady=self.u(6), font=(self.fam, 10))
        notes.tag_configure("b", font=(self.fam, 10, "bold"))
        for text, bold in notes_segments(rel.notes or "See the release for what's new."):
            notes.insert("end", text, ("b",) if bold else ())
        notes.configure(state="disabled")
        notes.grid(row=2, column=0, sticky="nsew")
        if du.can_install(lay):
            how = ("Update downloads it from GitHub, checks its SHA-256 and that it's signed by the same publisher as "
                   "this copy, then restarts Driftwatch. Your settings and reports stay as they are.")
        elif lay.kind == "scoop":
            how = f"This copy came from Scoop, which updates it: run  {du.scoop_command()}  in a terminal."
        else:
            how = "Download it from the release page."
        lab = ttk.Label(f, text=how, style="Hint.TLabel", justify="left", wraplength=self.u(560))
        lab.grid(row=3, column=0, sticky="w", pady=(8, 8))
        self.wrap(lab, f, self.u(28))
        row = ttk.Frame(f)
        row.grid(row=4, column=0, sticky="ew")
        self.b_close_upd = ttk.Button(row, text="Not now", command=self.update_dialog_close)
        self.b_close_upd.pack(side="right")
        ttk.Button(row, text="See the release", command=lambda: open_url(rel.page)).pack(side="right", padx=6)
        self.b_do_upd = None
        if du.can_install(lay):
            self.b_do_upd = ttk.Button(row, text="Update and restart", style="Run.TButton",
                                       command=lambda: self.start_update(rel, lay))
            self.b_do_upd.pack(side="left")
        elif lay.kind == "scoop":
            ttk.Button(row, text="Copy the command", command=lambda: (
                self.root.clipboard_clear(), self.root.clipboard_append(du.scoop_command()),
                self.say(f"Copied “{du.scoop_command()}”."))).pack(side="left")
        w.protocol("WM_DELETE_WINDOW", self.update_dialog_close)
        w.update_idletasks()
        w.geometry(f"+{self.root.winfo_rootx() + self.u(60)}+{self.root.winfo_rooty() + self.u(60)}")

    def update_dialog_close(self):
        if self.upd_busy:  # downloading: this is Cancel
            self.upd_cancel.set()
            return
        if self.upd_win is not None and self.upd_win.winfo_exists():
            self.upd_win.destroy()
        self.upd_win = None

    def start_update(self, rel, lay):
        if self.worker is not None and self.worker.is_alive():
            messagebox.showinfo(APP, "An audit is running. Let it finish, or cancel it, then update.", parent=self.upd_win)
            return
        self.upd_busy = True
        self.upd_cancel.clear()
        if self.b_do_upd is not None:
            self.b_do_upd.configure(state="disabled")
        self.b_close_upd.configure(text="Cancel")
        self.b_run.configure(state="disabled")
        q, cancel = self.q, self.upd_cancel

        def progress(text, frac):
            q.put(("upd_progress", text, frac))

        def work():
            try:
                if lay.kind == "onefile":
                    q.put(("upd_ready", lay, du.install_onefile(rel, lay, progress, cancel)))
                else:
                    q.put(("upd_ready", lay, du.stage_folder(rel, lay, progress, cancel)))
            except du.Cancelled:
                q.put(("upd_failed", None))
            except (du.UpdateError, OSError) as e:
                q.put(("upd_failed", str(e)))
            except Exception as e:  # noqa: BLE001 - shown to the user
                q.put(("upd_failed", f"{type(e).__name__}: {e}"))
        bg(work)

    def update_ready(self, lay, path):
        """The new version is in place (Driftwatch.exe) or unpacked and checked (the folder build): start it and
        close this one."""
        self.say("Restarting…")
        if lay.kind == "onefile":
            exe, old = path
            try:
                du.spawn([exe, "--updated"], exe.parent)
            except OSError as e:
                try:  # the swap is done: put the old program back before saying nothing changed
                    du.undo_onefile(exe, old)
                except OSError as e2:
                    self.update_failed(f"The new version wouldn't start ({e}), and the old one couldn't be put back "
                                       f"({e2}). Rename {old.name} to {exe.name} in {exe.parent} to get it back.",
                                       changed=True)
                    return
                self.update_failed(f"The new version wouldn't start: {e}. The old one is back.")
                return
        else:
            try:
                du.spawn([path, "--finish-update", lay.folder, os.getpid()], path.parent)
            except OSError as e:
                self.update_failed(f"Couldn't start the new version: {e}")
                return
        self.on_close()

    def update_failed(self, err, changed: bool = False):
        self.upd_busy = False
        self.b_run.configure(state="normal" if self.worker is None or not self.worker.is_alive() else "disabled")
        self.pb.configure(value=0)
        if self.upd_win is not None and self.upd_win.winfo_exists():
            if self.b_do_upd is not None:
                self.b_do_upd.configure(state="normal")
            self.b_close_upd.configure(text="Not now")
        if err is None:
            self.say("Update cancelled.")
            return
        self.say("The update didn't go ahead.")
        self.logline(f"Update: {err}")
        rel = self.upd_rel
        if messagebox.askyesno(APP, f"The update didn't go ahead:\n\n{err}\n\n"
                               + ("" if changed else "Driftwatch is as it was. ")
                               + "Open the release page to download it yourself?", parent=self.upd_win or self.root):
            open_url(rel.page if rel else du.RELEASES)

    def after_update(self, flag: str):
        """Started by an update: say how it went, and tidy up what it left."""
        if flag == "--updated":
            self.say(f"Updated to {dw.VERSION}.")
            bg(lambda: (time.sleep(3), du.cleanup(after_update=True)))  # once the old copy has closed
        else:
            self.say(f"The update didn't work, so this is still {dw.VERSION}. Details: {du.log_path()}")

    def about(self):
        messagebox.showinfo(APP, f"Driftwatch {dw.VERSION}\n\nChecks AI agent work for silent changes, refusals and flags.\n"
                            "It reads your repos, Claude Code transcripts and chat export on this computer and never "
                            "goes online, except to a second-opinion endpoint you set, and to GitHub when it checks "
                            "for a new version (Help → Check for updates, or at start if you turn that on).\n\n"
                            "Its code has been reviewed by other AI models; REVIEW.md on GitHub lists what they "
                            "found and what was fixed.\n\n"
                            f"Free and open source (MIT).\n{REPO}")

    def on_close(self):
        self.remember_size()
        save_settings(self.collect())
        self.cancel.set()
        self.root.destroy()


def bg(fn) -> None:
    """Run fn on a background thread. Threads get the queue and plain values, never the window: if a thread held
    the last reference to it, Tk's objects would be freed on that thread, and Tk crashes when that happens."""
    threading.Thread(target=fn, daemon=True).start()


def audit_worker(opts: dw.Options, last: Path, q: queue.Queue, cancel: threading.Event) -> None:
    try:
        res = dw.run(opts, lambda m, f=None: q.put(("progress", m, f)), cancel)
        try:
            shutil.copyfile(res.json_path, last)
        except OSError:
            pass
        q.put(("done", res))
    except dw.Cancelled:
        q.put(("cancelled",))
    except Exception as e:  # noqa: BLE001 - shown to the user
        q.put(("error", f"{e}", traceback.format_exc()))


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


def borrow_console() -> None:
    """A windowed exe has no console of its own: borrow the one it was started from."""
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        try:
            import ctypes
            if ctypes.windll.kernel32.AttachConsole(-1):
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
                sys.stderr = sys.stdout
        except Exception:  # noqa: BLE001
            pass


def update_from_command_line(argv) -> int:
    """Driftwatch.exe --update [--no-restart]: the window's update, without the window. The release's update test
    runs it. Exit 0: up to date or updated; 1: it failed and nothing changed; 2: this copy can't update itself."""
    lay = du.layout()
    try:
        rel = du.check()
    except du.UpdateError as e:
        print(f"Couldn't check for a new version: {e}")
        return 1
    cur = du.current_version()
    if not rel.newer:
        print(f"Driftwatch {cur} is the latest version.")
        return 0
    print(f"Driftwatch {rel.version} is out; this is {cur}.")
    if lay.kind == "scoop":
        print(f"This copy came from Scoop: run  {du.scoop_command()}")
        return 2
    if not du.can_install(lay):
        print(f"Download it from {rel.page}")
        return 2
    restart = "--no-restart" not in argv

    def progress(text, frac):
        if frac is None:
            print(text, flush=True)
    try:
        if lay.kind == "onefile":
            exe, old = du.install_onefile(rel, lay, progress)
            print(f"Updated {exe} to {rel.version}.")
            if restart:
                try:
                    du.spawn([exe, "--updated"], exe.parent)
                except OSError as e:
                    try:
                        du.undo_onefile(exe, old)
                    except OSError as e2:
                        print(f"The new version wouldn't start ({e}), and the old one couldn't be put back ({e2}). "
                              f"Rename {old.name} to {exe.name} in {exe.parent} to get it back.")
                        return 1
                    print(f"The new version wouldn't start ({e}); the old one is back.")
                    return 1
        else:
            new = du.stage_folder(rel, lay, progress)
            du.spawn([new, "--finish-update", lay.folder, os.getpid()] + ([] if restart else ["--no-restart"]),
                     new.parent)
            print(f"{rel.version} is downloaded and checked; it replaces {lay.folder} as soon as this closes.")
    except (du.UpdateError, OSError) as e:
        print(f"Not updated: {e}")
        return 1
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["--cli"]:  # the exe doubles as the command line: Driftwatch.exe --cli --repos C:\code
        borrow_console()
        sys.exit(dw.main(argv[1:]))
    if argv[:1] == ["--finish-update"]:  # the new copy of the folder build, started by the old one (driftwatch_update)
        try:
            pid = int(argv[2])
        except (IndexError, ValueError):
            sys.exit(2)
        sys.exit(du.finish_update(argv[1], pid, restart="--no-restart" not in argv))
    if argv[:1] == ["--update"]:
        borrow_console()
        sys.exit(update_from_command_line(argv))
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
    # As big as it's useful at this display scale (980x800 at 100%, half as big again at 150%), but never taller than
    # the screen minus the taskbar and title bar (1366x768 laptops are common). App puts back the size you left it at.
    k = screen_scale(root)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    w, h = min(round(980 * k), sw - round(40 * k)), min(round(800 * k), sh - round(100 * k))
    root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h - round(60 * k)) // 2)}"
                  if "--screenshot" not in argv else f"{w}x{h}+8+8")
    app = App(root)
    for flag in ("--updated", "--update-failed"):
        if flag in argv:
            app.after_update(flag)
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
                # show a conversation finding: what you said, what Claude ran and printed, what it said
                pick = next((f.fingerprint for f in app.rows.values() if f.category == "claim-mismatch"), None)
                if pick:
                    app.tree.selection_set(pick)
                    app.tree.see(pick)
                root.after(700, lambda: (grab(root, shot), root.destroy()))
        root.after(900, app.start)
        root.after(1500, after_run)
    root.mainloop()
    return 0


if __name__ == "__main__":
    main()
