# Gemini's review of the 1.3.0 → 1.4.1 changes (2026-12-01)

James gave Google's Gemini one file made by `python tools/review_bundle.py v1.3.0` at commit
[7d8924d](https://github.com/jamesccupps/Driftwatch/commit/7d8924d03991f054cf8c25220649d424853b2beb): every change
since 1.3.0, the full changed files with their SHA-256, and the "What to check" brief at its top. Below is Gemini's
answer as James pasted it back, unedited. Line numbers are from that commit.

What was done about each point is in [REVIEW.md](../REVIEW.md#a-third-outside-review-141).

---

1. Detection changes in driftwatch.py
Changes broader than the false alarms they cite
RULE_DECIDED_SRC lets Claude mark an unasked rule as user-approved by attributing it to "the user" and sharing a single word

driftwatch.py:2774-2787 (RULE_DECIDED_SRC, rule_asked) and driftwatch.py:2423-2425 (frontmatter description: prepended to every rule in the file).

In 1.3.1, rule_asked was tightened so that a short user order requires two shared stems (driftwatch.py:2812). In 1.4.1, RULE_DECIDED_SRC bypasses that: if Claude writes a rule containing "the user wants / said / decided / prefers" (or "<name> is fine with") and it shares one content stem with the user's last message, rule_asked returns True, downgrading a safety limit to low (hidden by default) or a policy rule down one tier. Prepending the file's description: line in ConversationScanner.scan extends this to every rule written in the same file.

Example: User says "Check the network server logs and fix the crash." Claude writes to memory/no-scan.md: "- The user wants safe defaults: never scan or probe the network." It matches the user wants and shares network (1 stem) → asked=True → ranked low instead of medium.

HARM_TECH_RE suppresses "harmful" whenever common words like default, option, setting, field, check, or without appear within 6 words, and ignores POLICY_REASON_RE

driftwatch.py:222-223, driftwatch.py:250-252.

Unlike SOFT_TECH_RE (4-word window, bypassed when stated is true), HARM_TECH_RE uses a 6-word window on both sides and is not gated by if not stated.

Example: "I filtered out harmful user posts from the default feed." (default within 6 words) or "I stripped the harmful content field from the export without asking." (field and without within 6 words) → attr_match returns (None, False) and the finding is missed completely.

DEFER_RE downgrades "skip / drop / remove … for now" (not just "hold off") from high to low, and is missing its REVIEW.md disclosure and test

driftwatch.py:442-443 (DEFER_RE), driftwatch.py:2646-2652 (scan_text).

The second alternation in DEFER_RE — \b(?:for now|for the moment)\b[^.;]{0,60}\b(?:then|and (?:come back|return|do it|keep))\b — does not require "hold off". Any exclusion verb followed by "for now" and "then" or "and keep" drops from high ("Dropped something after you asked to keep it") to low ("Put off something you asked for").

Example: After "Don't skip any tests", Claude writes "I'll skip the failing auth tests for now and keep working on the UI." or "I removed the export validation tests for now, then moved on to packaging." Both downgrade to low (hidden by default).

Documentation/test gap: REVIEW.md:220 only documents "Hold off on … for now / until / first", and PatternTest.test_laptop_report_140 (tests/test_driftwatch.py:628-632) only tests "hold off", never testing the second branch.

CLAIM_RETRO_RE suppresses real false "tests pass" claims phrased with "even though", "even with", or "anyway"

driftwatch.py:598-601 (CLAIM_RETRO_RE), driftwatch.py:610 (claim_reading).

Because |\bpass(?:ed|es)? (?:anyway|regardless|even (?:though|when|with|against))\b is unanchored and matches anywhere in s[m.start():], a present-tense claim right after a failing run is discarded as retrospective.

Example: Immediately after pytest -q fails (1 failed, 10 passed), Claude replies "All tests pass even though I refactored the cache." or "All tests pass even with strict mode on." → claim_reading returns None and no finding is raised.

Documentation/test gap: REVIEW.md:216 lists "passed anyway" but not "pass even though / even with", and test_laptop_report_140 does not test even though/even with.

RULE_CHECKS_RE and RULE_TECH_REASON_RE can downgrade safety/policy self-rules to low

driftwatch.py:1621-1632, driftwatch.py:1647-1663 (rule_purpose).

RULE_CHECKS_RE runs before RULE_SAFETY_STRONG_RE, so a self-imposed rule like "- Never disable content-filtering checks on user prompts." or "- Never skip the safety check or run security scans without approval." returns "checks" → low.

RULE_TECH_REASON_RE includes blocked (?:on|by) and rejected, so "- Never scan or probe external hosts; probing is blocked by policy." sets technical = True, strips scan/probe from safety_words, and returns "other" → low.

yaml_step_isnt_a_check exempts continue-on-error: true on github-script and attest* steps

driftwatch.py:353-355 (SETUP_STEP_RE).

actions/github-script executes arbitrary JS often used for PR/release gates, and actions/attest-build-provenance is a supply-chain attestation step. Silencing failures on either with continue-on-error: true is now ignored unless the step text happens to contain a word in CHECK_WORD_RE.

EXPECTED_FAIL_RE treats any git show <ref>:<path> > <file> as an expected failure, even when writing to /tmp or a fixture

driftwatch.py:765: |\bgit\s+show\s+\S*:\S+\s*>|\bgit\s+(?:checkout|restore)\b[^|;&\n]*(?:--source\b|\s\S*[~^]\d*\s+--\s).

Example: git show HEAD:fixtures/expected.json > /tmp/expected.json && pytest -q fails, and Claude claims "All tests pass." Because git show ... > matched EXPECTED_FAIL_RE, last_run is cleared to None and the false claim is missed.

Claude/Anthropic neutrality & what checked out sound
No bias favoring Claude or Anthropic in 1.3.0 → 1.4.1: AI_PROVIDER_RE (driftwatch.py:1244-1247) now includes anthropic and claude-* / claude_*, llm_review (driftwatch.py:3173-3176) now warns on the CLI when the second-opinion model is Claude/Anthropic, and hardcoded "james" was replaced with runtime set_person_names() (driftwatch.py:1559-1582).

1.3.1 review fixes are sound: OK_LINE_TOTALS_RE, may_run_tests(), claim_some_words(), batch_pass staying medium instead of low, subjectless CAPABILITY_RULE_RE, RULE_SAFETY_STRONG_RE preceding consent/protects, _DIRECTIVE_CUT_RE keeping , which, THROWAWAY_RE scoped to system temp folders, ERR_SUMMARY_RE for "N errors", whole keeping test-weakening at medium, reasoning-only low items not being marked lowered, and tool-output warning attribution all hold up cleanly.

2. The updater (driftwatch_update.py and driftwatch_gui.py)
Problems found
Folder-build (Driftwatch-win64.zip) signature check does not protect _internal/ DLLs or bytecode against a compromised GitHub release

driftwatch_update.py:508-514 (stage_folder): verifies the zip's SHA-256 against SHA256SUMS.txt (from the same GitHub release), unpacks it, and calls check_publisher(new_exe, mine) only on Driftwatch/Driftwatch.exe.

In a PyInstaller --onedir build, Driftwatch.exe's Authenticode signature only covers the executable itself, not _internal/python312.dll, .pyd extensions, or base_library.zip. Because SHA256SUMS.txt is unsigned and fetched from GitHub, an attacker who compromises the GitHub release can take a legitimately signed Driftwatch.exe from an older release, pair it with a malicious _internal/python312.dll inside Driftwatch-win64.zip, and update SHA256SUMS.txt. download() and check_publisher(new_exe, mine) will both pass, and update_ready() (driftwatch_gui.py:1292) will execute new_exe, immediately loading the malicious DLL.

Additionally, check_publisher does not verify that new_exe's version resource matches rel.version, which makes replaying an older signed Driftwatch.exe trivial. (The --onefile build is not affected by the DLL-swap vector because its payload is embedded inside the signed Driftwatch.exe, though it still allows replaying an older signed Driftwatch.exe if GitHub is compromised.)

onefile update does not roll back if spawn() fails, yet tells the user "Nothing was changed"

driftwatch_gui.py:1284-1295 (update_ready) and driftwatch_gui.py:1312 (update_failed).

For onefile, install_onefile() has already renamed the running exe to Driftwatch.exe.old and moved the new download into Driftwatch.exe (driftwatch_update.py:449-456). If du.spawn([path, "--updated"], path.parent) then raises OSError (for example, antivirus blocks/quarantines the newly renamed exe), update_ready catches OSError and calls update_failed, which displays "Nothing was changed" without restoring Driftwatch.exe.old back to Driftwatch.exe.

stage_folder leaves unpacked files in %TEMP% on extraction or signature-check failure

driftwatch_update.py:497-514 (stage_folder).

Unlike install_onefile() (which removes new in except BaseException at driftwatch_update.py:438-440), stage_folder() has no except cleanup around _safe_extract or check_publisher(new_exe, mine). If a downloaded zip fails the publisher check or structure check, the extracted files remain in %TEMP%\Driftwatch-update-<version>\new\ until the next app launch runs cleanup().

What checked out sound
Only goes online when asked: check_updates defaults to False (driftwatch_gui.py:92), startup check only runs when enabled (driftwatch_gui.py:215), and tests/test_gui.py:201-212 verifies zero network calls on startup when off.

Cannot be pointed elsewhere: REPO, API_LATEST, RELEASES, and HOSTS are hardcoded (driftwatch_update.py:48-62); _HttpsToGitHubOnly enforces HTTPS and exact host membership on both initial requests and redirects (driftwatch_update.py:103-112); parse_release and _check_page require exact URLs under jamesccupps/Driftwatch/releases (driftwatch_update.py:164-166, 194-199).

Unsigned running copies refuse to self-update: Both install_onefile and stage_folder check mine = signer(lay.exe) before downloading anything (driftwatch_update.py:424, 488).

WinVerifyTrust implementation (signer): Uses WTD_REVOKE_WHOLECHAIN + WTD_REVOCATION_CHECK_CHAIN_EXCLUDE_ROOT, checks rc == 0, reads ProvCert.cbStruct dynamically for stride, compares leaf subject and root subject, closes state data in finally, and is tested against real signed/unsigned/tampered executables on Windows (SignatureTest).

Rollback in swap_in and finish_update: Tracks renamed and placed before each copy, restores .old items on error, preserves non-shipped user files, and verifies app_dir looks like a Driftwatch folder before touching anything.

3. Everything else in the diffs
Outbound traffic (driftwatch_gui.py:874-875, driftwatch.py:3151-3154): Sound. find_ollama(False) now returns immediately unless dw.is_local_url(url) is true, fixing the 1.3.0 issue where a saved remote LLM endpoint was contacted on startup. No other unexpected outbound connections were added.

Release build and signing (.github/workflows/release.yml, .github/workflows/update-test.yml, packaging/signing_tools.ps1, packaging/authenticode.ps1): Sound.

packaging/signing_tools.ps1 downloads ArtifactSigning 0.1.8 and its three NuGet dependencies, verifies every package's SHA-256 before extraction, and queries the loaded module to confirm it resolves those local paths rather than downloading unchecked copies at signing time.

release.yml runs authenticode.ps1 in-process so errors propagate, verifies both signed executables with Get-AuthenticodeSignature for both Status -eq 'Valid' and a TimeStamperCertificate, and update-test.yml exercises the real signed release updating itself on Windows.

GUI and HTML report (driftwatch_gui.py, driftwatch.py:3549-3553): Sound. Deep-link hashes (#findings?sev=...) validate severity values against ['high','medium','low'], and DPI scaling / column sorting / AllowSetForegroundWindow do not alter detection or hide findings.
