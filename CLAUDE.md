# Driftwatch: notes for Claude Code

Driftwatch audits AI agent work, Claude's included, for silent changes. A Claude session working on it is the
thing being audited, so the rules below are stricter than usual. Read them first.

## Rules

1. **Never weaken a check to quiet a finding** without a test that proves the false alarm (`PatternTest` or
   `tests/fixtures.py`), and a new row in REVIEW.md's table if it lowers what Driftwatch reports. Say so in the
   commit message.
2. **Nothing treats Claude or Anthropic differently.** The only uses are listed in REVIEW.md; adding one needs the
   same.
3. **Standard library only, nothing online** except the second opinion the user sets up, the window's
   `localhost:11434` Ollama check, and the update check (`driftwatch_update.py`: GitHub only, only when the user
   asks or has turned on the check at start, which is off by default). The owner decided this on 2026-12-01.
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
- `driftwatch_update.py`: updates for the Windows downloads (Help → Check for updates). Installs a release only if
  its SHA-256 matches `SHA256SUMS.txt`, it's Authenticode-signed by the same publisher as the running copy, its
  version resource is the release's version, and (folder build) the files beside the exe match the `DriftwatchFiles`
  string in its version resource (`folder_digest`; `build_windows.py` builds the folder twice to write it).
  Driftwatch.exe swaps by rename; the folder build stages in %TEMP% and swaps with `--finish-update`; Scoop copies
  defer to `scoop update`. What it reads from a release (tag `vX.Y.Z`, the three file names, the zip's `Driftwatch/`
  folder, the version resource and `DriftwatchFiles` with folder_digest's format) can't change. `update-test.yml` has each new release update itself on Windows.
- `driftwatch_gui.py`: the window (Tk). The Results tab lists findings and shows the selected one's lines;
  "Not a problem" is saved in `dismissed.json` next to the settings. Background threads get the queue, never the
  window (see `bg()`). `--demo` runs it on the made-up case; `--selftest` opens and closes it; `--cli` passes
  through to the command line (the exe uses it).
- `Driftwatch.cmd`, `Driftwatch.pyw`, `driftwatch.sh`: launchers from source.
- `site/`: the project page (Pages workflow, Source = GitHub Actions). James is described only as a facilities
  director: no employer, city or state.
- `packaging/`: the Windows build (`build_windows.py`), signing (`authenticode.ps1`, `signing_tools.ps1`), hash-pinned
  tool lists, and VirusTotal's verdict on a build (`virustotal.py`).
- `tools/review_bundle.py <base>`: one markdown file of what changed since a release or commit, built from git, for
  an outside review the owner runs (an AI chat that takes uploads). Make one after detection or updater changes,
  before release.
- `reviews/`: outside reviews' full text, as the owner pasted them back, unedited. REVIEW.md's "Outside reviews"
  says what was done about each point. Never edit a review; a wrong point is answered in REVIEW.md.

## Commands

```sh
python -m unittest discover -s tests -v
python driftwatch_gui.py --demo
python driftwatch.py --repos . --all-commits --open
```

## Releases

1. Bump `VERSION` (driftwatch.py) and `version` (pyproject.toml). A test checks they agree, along with
   `release-notes/vX.Y.Z.md` and a `CHANGELOG.md` entry.
2. The owner has every change to code, tests or the build since the last outside review reviewed
   (`tools/review_bundle.py <last reviewed commit>`; REVIEW.md's "Outside reviews" names it). Its answer goes in
   `reviews/` and each point into REVIEW.md, fixed or answered, before the release. Docs that only record a review's
   outcome don't need another round.
   The README, site and SECURITY.md describe this without a count of rounds; keep it that way.
   Ask the owner before tagging. Tag `vX.Y.Z` and push it.
3. `release.yml` tests, builds `Driftwatch.exe`, runs it, and attaches the exe, the zip and `SHA256SUMS.txt`.
   A file on a release is never replaced; a bad file is fixed with a new version.
4. Signing runs when the repository variable `SIGNING` is `on`: Azure trusts a federated credential for
   `repo:jamesccupps@148652101/Driftwatch@1476832333:environment:release` (GitHub's subject format with owner
   and repository IDs, for repositories made after July 2026) on the "Slate signing" app registration, the `release`
   environment allows only `v*` tags and holds the `AZURE_*` secrets (IDs, not passwords).
   `packaging/signing_tools.ps1` installs the ArtifactSigning module and the packages it signs with, each pinned by
   SHA-256; a new module version means new hashes, checked against what the PowerShell Gallery and nuget.org
   publish. The owner doesn't want a file antivirus flags tied to his signature. Before signing, the `virustotal`
   job sends that run's unsigned exe and zip to VirusTotal (`packaging/virustotal.py`, from HW-Blackbox; repository
   secret `VT_API_KEY`) and puts the verdict in the run's summary; a major engine (its `MAJOR` list: Microsoft, ESET,
   Kaspersky, Bitdefender…) flagging a file fails the job, and then nothing is signed or published. The `release`
   environment also needs his approval (required reviewer, since 2026-12-01): he reads the summary, then approves or
   rejects. Unsigned PyInstaller builds draw machine-learning false alarms from small engines (Bkav, DeepInstinct,
   SecureAge gave 1.4.1's unsigned builds 3 of about 69; one build also drew Microsoft's `Wacatac.B!ml`, which
   Microsoft cleared as a false positive); that's his call, never a reason to skip the check. After publishing,
   `virustotal.yml` checks the published files and adds a "VirusTotal, …" line to the end of the notes; it also runs
   by hand for any release (Actions → VirusTotal → Run workflow, with the tag). PyPI runs when `PYPI` is `on` (Trusted Publishing,
   environment `pypi`).
5. Update the Scoop manifest in jamesccupps/scoop-bucket (`bucket/driftwatch.json`: version, url, hash).
6. `update-test.yml` runs after `release.yml`: the released exe and folder build update themselves on Windows
   (`DRIFTWATCH_PRETEND_VERSION=0.0.1`). It first checks the release is marked Latest on GitHub (the updater offers
   the latest; a release made again in the browser can come out labelled None). It must pass; a broken updater is fixed with a new release, and copies on
   the broken one need one manual download.
7. SourceForge (`driftwatch`) mirrors each release through its GitHub integration. If a file is missing there (it
   misses files attached after the release was created), editing the release notes on GitHub re-triggers it.

Commit as `James Cupps <148652101+jamesccupps@users.noreply.github.com>`.
