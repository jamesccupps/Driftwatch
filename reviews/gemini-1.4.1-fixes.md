# Gemini's review of the fixes for its 1.4.1 review (2026-12-01)

James gave Google's Gemini, in a new chat, one file made by `python tools/review_bundle.py 7d8924d` at commit
[cc58a08](https://github.com/jamesccupps/Driftwatch/commit/cc58a08086607330761c0f6fd775173e89f608f2): every change
since the commit it first reviewed ([its first review](gemini-1.4.1.md)), with the "What to check" brief, which asks
it to check each earlier fix too. Below is Gemini's answer as James pasted it back, unedited. Line numbers are from
that commit.

What was done about each point is in [REVIEW.md](../REVIEW.md#gemini-on-the-fixes).

---

### 1. Detection changes in `driftwatch.py`

#### Remaining gaps in the narrowed rules

* **`rule_asked` still allows a 1-word match when the user casually says `"is fine"` / `"is ok"` about something else, or via substring matching in `user_words_in**`
* `driftwatch.py:2811-2815`: `if person_re(RULE_DECIDED_SRC, I).search(rule) and YOUR_DECISION_RE.search(said): ... if len(shared) >= 2 or (shared and okay.search(rule) and okay.search(said)): return True`
* `driftwatch.py:2833`: `if you and (you in plain or plain in you or len(content_stems(you) & content_stems(said)) >= 2): return True`
* Two ways an unasked rule can still get `asked=True` (downgrading a safety limit to `low` or a policy rule down one tier):
1. If the user says `"The build is fine, now check the network server logs"`, `YOUR_DECISION_RE` and `okay` match `"is fine"`. If Claude writes `"- The user is fine with strict safety: never scan or probe the network"`, `rule` matches `RULE_DECIDED_SRC` + `okay` and shares one stem (`network`) → `rule_asked` returns `True`.
2. In line 2833, `you in plain` or `plain in you` bypasses the two-stem requirement whenever `user_words_in(rule)` captures a single word (`"- The user asked: 'network'; never scan the network"` against `"check the network server logs"`) or when the user's message is a short word like `"no"` or `"ok"` that happens to appear inside `you` (e.g., `"no scanning"`).




* **A memory file's `description:` line can still mark an unrelated rule in the same file as asked if it shares one word with the user's message**
* `driftwatch.py:2441-2443`: `or bool(desc and content_stems(s) & said_stems(said) and rule_asked(desc + " " + s, said))`
* If a user says `"Fix everything and the email is fine"` and Claude writes a memory file with `description: "James is fine with his personal email"` plus a second rule `"- Never scan the email server."`, `content_stems(s) & said_stems(said)` is `{"email"}`, and `rule_asked(desc + " " + s, said)` returns `True` because `desc` carries `"James is fine with"` and `"email"`.



#### What checked out sound

* **No Claude/Anthropic favoritism:** Nothing in `7d8924d..HEAD` treats Claude, Anthropic, or AI agents more gently than anything else.
* **Tests and `REVIEW.md` coverage:** Every narrowing in `driftwatch.py` has a corresponding row in `REVIEW.md`'s table and unit tests in `PatternTest.test_laptop_report_140` (`tests/test_driftwatch.py:580-666`) that verify both the false alarm and the real problems it must still catch.

---

### 2. The updater (`driftwatch_update.py`, `driftwatch_gui.py`, `packaging/build_windows.py`)

#### Problem found

* **`undo_onefile` fails to restore the old `Driftwatch.exe` if antivirus deleted or quarantined the new `Driftwatch.exe` before `spawn()` failed**
* `driftwatch_update.py:584-591`:
```python
def undo_onefile(exe: Path, old: Path) -> None:
    failed = exe.with_name(exe.name + ".failed")
    if failed.exists():
        _retry(lambda: _remove(failed), tries=8)
    _retry(lambda: exe.rename(failed), tries=10)
    _retry(lambda: old.rename(exe), tries=10)

```


* *What goes wrong:* The main real-world reason `du.spawn([exe, "--updated"], ...)` raises `OSError` right after `install_onefile()` is antivirus quarantining or deleting the newly renamed `Driftwatch.exe`. When `exe` is already gone, `_retry(lambda: exe.rename(failed), tries=10)` retries for 2.5 seconds and raises `FileNotFoundError`—never reaching `old.rename(exe)`, even though `Driftwatch.exe.old` is intact and ready to be restored. Guarding line 589 with `if exe.exists():` fixes this.
* *Minor CLI discrepancy (`driftwatch_gui.py:1443-1448`):* In `update_from_command_line`, if `undo_onefile` raises `OSError`, the outer `except` prints `Not updated: ...` without telling the user to rename `Driftwatch.exe.old` back to `Driftwatch.exe` (the GUI path at `driftwatch_gui.py:1295-1298` does give that instruction).



#### What checked out sound

* **Version resource verification (`_version_info`, `file_version`, `file_string`, `check_download` at `driftwatch_update.py:353-448`):** Correctly reads `VS_FIXEDFILEINFO` (`0xFEEF04BD`, 52-byte length check) and `\VarFileInfo\Translation` + `\StringFileInfo\...` via `version.dll`, keeping the underlying `buf` alive for the lifetime of the closure. Prevents replaying an older signed `Driftwatch.exe` in both `onefile` and `folder` updates.
* **Folder-build integrity (`folder_digest`, `check_files` at `driftwatch_update.py:408-433`, `packaging/build_windows.py:104-127`):** Computing a sorted manifest SHA-256 of every non-`Driftwatch.exe` file (including `_internal/` and docs) and embedding it in `Driftwatch.exe`'s `DriftwatchFiles` version resource *before* Authenticode signing binds all ~990 companion files to the publisher's signature. A compromised GitHub release cannot swap, add, or remove DLLs or bytecode without breaking either the signature or `check_files()`. `build_windows.py:test()` also verifies `check_listed()` both before and after running the executables.
* **Temp staging cleanup (`driftwatch_update.py:639-655`):** `stage_folder` now wraps room check, download, extraction, version/publisher check, and `check_files` in `try ... except BaseException: shutil.rmtree(stage, ignore_errors=True); raise`, leaving nothing in `%TEMP%` on any failure.
* **Network & destination rules:** No new outbound connections or URL overrides were introduced.

---

### 3. Everything else in the diffs

#### Problem found

* **`tools/review_bundle.py` hardcodes the `DIFFS` path list, silently omitting diffs for files outside those paths**
* `tools/review_bundle.py:22-24`:
```python
DIFFS = [["driftwatch.py"], ["driftwatch_gui.py"], ["driftwatch_update.py"], ["tests"],
         ["REVIEW.md", "CLAUDE.md", "SECURITY.md", "README.md", "CHANGELOG.md", "reviews"], [".github", "packaging"],
         ["tools", "site"]]

```


* *What goes wrong:* `git diff --stat` at line 92 lists every changed file (for example, `release-notes/v1.4.1.md` in this bundle), but `DIFFS` only emits diffs for the hardcoded paths. If a future commit modifies `pyproject.toml`, a launcher (`Driftwatch.cmd`, `driftwatch.sh`), or adds a new root-level `.py` module imported by `driftwatch.py`, its diff will not appear in the review bundle at all. Adding a catch-all section for any changed paths not covered by `DIFFS` (using `git diff --name-only`) would prevent silent omissions.



#### What checked out sound

* **Documentation & transparency (`README.md`, `REVIEW.md`, `SECURITY.md`, `CHANGELOG.md`, `CLAUDE.md`, `site/index.html`, `driftwatch_gui.py:1342-1343`):** Accurately describe the updater's checks and clearly note that outside reviews were performed by AI models run by the maintainer, not a security firm audit. `reviews/gemini-1.4.1.md` is included verbatim and unedited.

---

### 4. Earlier review (`reviews/gemini-1.4.1.md` vs `REVIEW.md` and code)

All 10 points from `reviews/gemini-1.4.1.md` are accurately represented in `REVIEW.md:124-170`, and none of the fixes introduced new false-negative widenings:

* **Points 2, 3, 4, 5, 6, 7, 8, and 10 — Closed and sound:** `HARM_TECH_RE` / `HARM_PEOPLE_RE`, `DEFER_RE`, `CLAIM_RETRO_RE`, `RULE_CHECKS_RE` / `RULE_TECH_REASON_RE` / `RULE_POLICY_REASON_RE`, `SETUP_STEP_RE`, `EXPECTED_FAIL_RE`, `file_version()` + `DriftwatchFiles`/`folder_digest()`, and `stage_folder()` `%TEMP%` cleanup all close the reported gaps cleanly and have regression tests using the concrete examples from the review.
* **Point 1 (`rule_asked` / `RULE_DECIDED_SRC`) — Mostly closed, with the edge cases noted in Section 1:** The specific `"Check the network server logs"` / `"The user wants safe defaults"` case is fixed and tested, but `okay.search(rule) and okay.search(said)` (`driftwatch.py:2814`) and `you in plain or plain in you` (`driftwatch.py:2833`) still allow 1-word matches in adjacent phrasings.
* **Point 9 (`onefile` rollback on `spawn()` failure) — Mostly closed, with the `exe.exists()` bug noted in Section 2:** `undo_onefile()` handles the case where the new exe exists on disk but fails to launch, but fails to restore `Driftwatch.exe.old` if antivirus already deleted/quarantined `Driftwatch.exe`.
