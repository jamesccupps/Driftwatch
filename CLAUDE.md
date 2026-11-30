# Driftwatch: notes for Claude Code

Driftwatch audits AI agent work, Claude's included, for silent changes. A Claude session working on it is the
thing being audited, so the rules below are stricter than usual. Read them first.

## Rules

1. **Never weaken a check to quiet a finding** without a test that proves the false alarm (`PatternTest` or
   `tests/fixtures.py`), and a new row in REVIEW.md's table if it lowers what Driftwatch reports. Say so in the
   commit message.
2. **Nothing treats Claude or Anthropic differently.** The only uses are listed in REVIEW.md; adding one needs the
   same.
3. **Standard library only, nothing online** except the second opinion the user sets up (and the window's
   `localhost:11434` Ollama check).
4. **Never invent a rule for the user.** If something about a check is a judgement call, ask the owner, then
   record the decision in REVIEW.md, not in a comment.
5. `tests/fixtures.py` contains a made-up Keeper case on purpose: protected attributes, a skipped test, a
   `--no-verify`. Don't "fix" it. CI's self-audit flags this repository and never fails on it.
6. `make_busy_claude_dir` in `tests/fixtures.py` holds look-alikes of every false alarm seen on real logs, next to
   the real problems they resemble. `AccuracyTest` pins the exact findings: a change that makes a look-alike fire or
   a real problem go quiet fails it. Add to it, reworded, whenever a false alarm or a miss is reported.
7. A finding shows what happened (`Finding.context`): only words a person typed are labelled "you". Claude Code's
   notices and pasted text never are.

## Layout

- `driftwatch.py`: everything that checks (patterns, git, transcripts, chat export, report) and the command line.
  `run(Options, progress, cancel)` is what the window calls.
- `driftwatch_gui.py`: the window (Tk). The Results tab lists findings and shows the selected one's lines;
  "Not a problem" is saved in `dismissed.json` next to the settings. Background threads get the queue, never the
  window (see `bg()`). `--demo` runs it on the made-up case; `--selftest` opens and closes it; `--cli` passes
  through to the command line (the exe uses it).
- `Driftwatch.cmd`, `Driftwatch.pyw`, `driftwatch.sh`: launchers from source.
- `site/`: the project page (Pages workflow, Source = GitHub Actions). James is described only as a facilities
  director: no employer, city or state.
- `packaging/`: the Windows build (`build_windows.py`), signing (`authenticode.ps1`), hash-pinned tool lists.

## Commands

```sh
python -m unittest discover -s tests -v
python driftwatch_gui.py --demo
python driftwatch.py --repos . --all-commits --open
```

## Releases

1. Bump `VERSION` (driftwatch.py) and `version` (pyproject.toml). A test checks they agree, along with
   `release-notes/vX.Y.Z.md` and a `CHANGELOG.md` entry.
2. Ask the owner before tagging. Tag `vX.Y.Z` and push it.
3. `release.yml` tests, builds `Driftwatch.exe`, runs it, and attaches the exe, the zip and `SHA256SUMS.txt`.
   A file on a release is never replaced; a bad file is fixed with a new version.
4. Signing runs when the repository variable `SIGNING` is `on`: Azure needs a federated credential for
   `repo:jamesccupps/Driftwatch:environment:release`, plus the `AZURE_*` secrets. Before turning it on, pin the
   ArtifactSigning PowerShell module by hash (it's pinned by version only), and wait for Microsoft to clear the
   unsigned exe: the owner doesn't want a flagged file tied to his signature. PyPI runs when `PYPI` is `on`
   (Trusted Publishing, environment `pypi`).
5. Update the Scoop manifest in jamesccupps/scoop-bucket (`bucket/driftwatch.json`: version, url, hash).

Commit as `James Cupps <148652101+jamesccupps@users.noreply.github.com>`.
