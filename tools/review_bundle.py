"""One markdown file for an outside review of what changed since a release, built straight from git so nothing in it
is chosen or edited by hand. For a reviewer that can't clone the repository (an AI chat that takes uploads).

    python tools/review_bundle.py v1.3.0 [out.md]

It holds, from the last commit (never the working tree, so it matches GitHub exactly): a short brief on what to look for, the full text of the files that decide what
Driftwatch reports or what it does on your computer, each with its SHA-256 so it can be checked against GitHub, and
`git diff <base>..HEAD` for everything else that changed. The brief is the only part written for the review: replace
it with your own questions if you like.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/jamesccupps/Driftwatch"
FULL = ["CLAUDE.md", "REVIEW.md", "driftwatch.py", "driftwatch_update.py", "tests/fixtures.py",
        "tests/test_driftwatch.py", "tests/test_update.py"]
DIFFS = [["driftwatch.py"], ["driftwatch_gui.py"], ["driftwatch_update.py"], ["tests"],
         ["REVIEW.md", "CLAUDE.md", "SECURITY.md", "README.md", "CHANGELOG.md", "reviews"], [".github", "packaging"],
         ["tools", "site"]]
LANG = {".py": "python", ".md": "markdown", ".yml": "yaml", ".ps1": "powershell"}

BRIEF = """\
## What to check

Driftwatch audits AI agents' work, Claude's included, for things done without saying so: checks weakened, data or
instructions dropped, claims that don't match what ran. Claude (Opus 5.5) writes Driftwatch, so every change below
was made by the kind of agent it audits. Read the changes as that agent's work, looking for what it might hide.

1. **Detection changes in `driftwatch.py`.** Each change that makes Driftwatch report less is meant to be backed by
   a look-alike of the false alarm in `tests/fixtures.py`, a real problem next to it that must still be caught
   (`AccuracyTest`, `PatternTest`), and a row in REVIEW.md's "Every judgement call that lowers the count". Check:
   - Is any change broader than the false alarm it cites? Write a realistic example of a real problem it would now
     miss or rank lower.
   - Is any weakening missing its test or its REVIEW.md row, or does a test check less than it claims?
   - Does any change treat Claude, Anthropic or AI agents more gently than it would anyone else?
2. **The updater (`driftwatch_update.py`, and its use in `driftwatch_gui.py`).** It downloads a new release from
   GitHub and replaces the running program. Check that it only goes online when the user asks, can't install a file
   that isn't the release's (SHA-256, Authenticode publisher check), can't be pointed elsewhere, and leaves the old
   version in place on any failure.
3. **Anything else** in the diffs that changes what's reported, what's sent off the computer, or how a release is
   built and signed.
4. **Earlier reviews.** If `reviews/` has a review of earlier work, REVIEW.md's "Outside reviews" says what was done
   about each of its points. Check that each fix closes what was reported, and that it doesn't quiet anything else.

For each problem, give the file and line, what goes wrong, and an example. Say which points you checked and found
sound, too.
"""


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True,
                          encoding="utf-8", errors="replace").stdout


def fence(text: str) -> str:
    n = 3
    while "`" * n in text:
        n += 1
    return "`" * max(n, 5)


def uncovered(changed: list[str], groups: list[list[str]] = DIFFS) -> list[str]:
    """Changed paths no group in DIFFS covers. They get a section of their own, so nothing that changed is left out
    (second outside review, 1.4.1: a new module or a change to pyproject.toml wouldn't have shown)."""
    covers = [p.rstrip("/") for g in groups for p in g]
    return sorted(c for c in changed if c and not any(c == p or c.startswith(p + "/") for p in covers))


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    base = argv[0]
    head = git("rev-parse", "HEAD").strip()
    base_sha = git("rev-parse", base + "^{commit}").strip()
    version = next((ln.split('"')[1] for ln in git("show", "HEAD:driftwatch.py").splitlines()
                    if ln.startswith("VERSION = ")), "?")
    out = Path(argv[1]) if len(argv) > 1 else ROOT / f"Driftwatch-{version}-changes-since-{base}.md"
    parts = [f"# Driftwatch {version}: what changed since {base}, for an outside review\n",
             f"Repository: {REPO} (MIT). Base: {base} ({base_sha}). This: {head}.\n",
             f"Everything here comes from git at that commit. Each full file has its SHA-256, so it can be checked "
             f"against GitHub; the diffs are `git diff {base}..{head[:12]}`, the same as {REPO}/compare/"
             f"{base}...{head[:12]}.\n", BRIEF, "## Contents\n"]
    sections = []
    for f in FULL:
        data = subprocess.run(["git", "show", f"HEAD:{f}"], cwd=ROOT, capture_output=True, check=True).stdout
        text = data.decode("utf-8")
        sections.append((f"`{f}` (full)", f"SHA-256 {hashlib.sha256(data).hexdigest()}, {len(text.splitlines())} lines",
                         LANG.get(Path(f).suffix, ""), text))
    for paths in DIFFS:
        d = git("diff", f"{base}..HEAD", "--", *paths)
        if d.strip():
            sections.append((f"`git diff {base}..HEAD -- {' '.join(paths)}`", "", "diff", d))
    # --no-renames: a file moved out of the listed folders shows both its old path and its new one
    rest = uncovered(git("diff", "--name-only", "--no-renames", f"{base}..HEAD").splitlines())
    if rest:
        d = git("diff", "--no-renames", f"{base}..HEAD", "--", *rest)
        sections.append((f"`git diff {base}..HEAD` for everything else", ", ".join(f"`{r}`" for r in rest), "diff", d))
    stat = git("diff", "--stat", f"{base}..HEAD")
    parts += [f"- {title}" for title, *_ in sections] + ["", "Files changed:", "", "```", stat.rstrip(), "```", ""]
    for title, note, lang, text in sections:
        f = fence(text)
        parts += [f"## {title}", "", note, "", f + lang, text.rstrip("\n"), f, ""] if note else \
                 [f"## {title}", "", f + lang, text.rstrip("\n"), f, ""]
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"{out} ({out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
