# Gemini's review of the command-names fix (2026-12-01)

James gave Google's Gemini, in a new chat, one file made by `python tools/review_bundle.py 4282693` at commit
[f85e672](https://github.com/jamesccupps/Driftwatch/commit/f85e672f074d1b5197837a81dfdb3518d6b3f47c): the fix for
[its previous note](gemini-1.4.1-desktop-2.md). Below is Gemini's answer as James pasted it into the chat, unedited
(it arrived as text, so its formatting is as pasted). Line numbers are from that commit.

---

No new problems or regressions found in `4282693..f85e672f074d`. The single edge case from `reviews/gemini-1.4.1-desktop-2.md` is closed, tested, and documented.
1. Detection changes in `driftwatch.py`

* No checks weakened and no Claude/Anthropic favoritism: The only code change strictly narrows `cmd_names` (making `claim_subject` less likely to downgrade a `high` `claim-mismatch` finding to `low`). Nothing treats Claude, Anthropic, or AI agents more gently.
* `names_in_command()` (`driftwatch.py:777-788`, `2482`) — Sound: Starts from `command_words(cmd)` (stripping quoted prose and here-documents) and adds back only quoted strings that match `_QUOTED_PATH_RE` (absolute/home paths, which may contain spaces, or single-token relative paths with a slash). Commit messages like `git commit -qm "final verdict on cache"`, `echo` strings, and here-documents no longer leak words into `cmd_names`, while quoted project paths like `"C:/Users/james/Desktop/repo-audit/PingerPlot"` and `'../Light-Beam'` are still recognized.
* Tests — Sound: Covered at both the unit level in `PatternTest.test_desktop_report_140` (`tests/test_driftwatch.py:624-630`) and end-to-end in `AccuracyTest` (`tests/fixtures.py:565-567`, `tests/test_driftwatch.py:160, 251`).

2. The updater (`driftwatch_update.py` and `driftwatch_gui.py`)

* Unchanged and sound: Neither `driftwatch_update.py` nor `driftwatch_gui.py` was modified in `4282693..HEAD` (`driftwatch_update.py` SHA-256 is unchanged from `4282693`).

3. Everything else in the diffs

* Documentation & site (`CHANGELOG.md`, `CLAUDE.md`, `README.md`, `REVIEW.md`, `SECURITY.md`, `site/index.html`) — Sound: Removing the hardcoded count of outside review rounds from the README, site, and `SECURITY.md` (and recording that convention in `CLAUDE.md:67`) is consistent and accurate. No changes to reporting, outbound network behavior, or release building and signing.

4. Earlier review (`reviews/gemini-1.4.1-desktop-2.md` vs `REVIEW.md` and code)

* Closed and sound: `reviews/gemini-1.4.1-desktop-2.md` is stored verbatim, `REVIEW.md:226-230` accurately summarizes its one note, and `names_in_command()` closes that gap without quieting any unrelated checks.
