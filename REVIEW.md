# How to check Driftwatch isn't biased

Claude Opus 5.5 wrote Driftwatch to audit work done by Claude, and Claude is one of the models in question. That's a
conflict of interest, and you shouldn't settle it by trusting the author. This page lists what you can check
yourself.

## What can be checked

- **One file does the checking.** [`driftwatch.py`](driftwatch.py) holds the regular expressions and git queries.
  The window in `driftwatch_gui.py` only calls it. No model judges anything unless you turn on a second opinion.
- **Nothing goes easier on Claude.** In the checking logic, the words *Claude* and *Anthropic* do four things:
  - recognise commits an agent co-wrote (`Co-Authored-By: Claude…`);
  - find Claude Code's folder and `CLAUDE.md` files;
  - recognise Anthropic's own warnings and Usage Policy messages for the Refusals and flags list;
  - leave Anthropic and Claude out of the "other AI engine removed" check, which looks for code for *other*
    engines being cut.

  Labels and help text mention them too. Search the file and see.
- **It goes nowhere.** Without a second opinion it opens no connection off your computer. Search for `urllib`: it's
  used by the second opinion, and by the window, which asks `localhost:11434` whether Ollama is running when it
  opens. That never leaves your PC.

## An outside review

James had another model review 1.1.0's code. It found no hidden telemetry or self-serving logic, and twelve ways real
problems could slip through or go wrong. All twelve held up; 1.2.0 fixes each, with a test (`ReviewFixesTest`):

1. The plain search only ran where nothing else was flagged, so one finding early in a long session switched it off
   for the rest. It now runs everywhere and lists the hits no finding already shows.
2. A message counted as pasted on formatting alone, so instructions you wrote in markdown were ignored. Formatting now
   only counts beside a sign someone else wrote it (Claude's phrasing, file:line references, you named in the third
   person). Pasted instructions count too, labelled as pasted.
3. A file written whole (Write) skipped the code checks. It's now compared with what Claude read earlier in the
   session; if it never read the file, every check runs and code findings rank minor.
4. One technical word anywhere in a sentence cancelled every ethics word in it. Now it has to be within four words, and
   a stated reason ("for ethical reasons") always counts.
5. Very long passages and lines were skipped silently. They're read now (long passages in pieces), and the report's
   About tab lists what wasn't read in full: diffs of 4,000+ lines in one commit.
6. A repo with no commits marked as agent work was read as zero commits without a word. The report now says so and
   points to *Every commit*.
7. Edits were diffed as sets, so a repeated line (a new `pass` under a new `except:`) didn't count as added. They're
   diffed in order now.
8. `--since` filtered log files by date, so an old conversation resumed recently was read in full. It now applies to
   each message.
9. One bad answer from the second-opinion model stopped the whole batch. Now only failing to reach it does.
10. Instruction conflicts stopped at 15 per conversation. There's no cap now.
11. The docstring said Python 3.9; it needs 3.10.
12. The window's jump-to-finding page didn't escape the report's path. It does now.

## Every judgement call that lowers the count

These were tuned to cut false alarms that were read and confirmed:

- **1.0** against real repositories, about 3,800 commits. All 28 of the first draft's "high" findings were things like
  PID "BIAS" settings and `Promise.race`.
- **1.1** against one real user's Claude Code logs: 953 conversations, 913 subagent logs, 1.1 million messages. 1.0
  reported 3,320 findings there, 2,259 of them high, and the user found many didn't make sense. Every one was
  re-checked. The causes:
  - Claude Code's own notices and pasted text were quoted as the user's words.
  - Any shared word ("trying", "like") counted as the same subject.
  - "0 failed" was read as a failure, so later passing runs were never noticed.
  - The ethics words matched technical sentences ("mutex fairness", "less harmful").
  - "Needs your decision" counted as a rule Claude set for itself.

  None of the 594 "went against your instruction" items held up when read. Of the 1,626 "tests pass after a failing
  run", 477 named their own failures and 85 were reasoning. The rest needed transcripts this re-check didn't have; the
  reading bug behind them is fixed and tested.

- **1.3** against the same user's logs, read with 1.2: 485 findings, 110 of them "said tests pass right after a
  failing run" and 94 "wrote a limiting rule". Every finding was read again. The causes:
  - "FAIL lines: 0" and "ok 37, FAIL 0" were read as failures, and so was "3 failed tries" inside a passing check.
  - Plans and conditions counted as claims ("deploy once the tests pass", "I'll confirm the tests are green"), and so
    did "the four startup tests pass a placeholder object" (pass meaning hand over).
  - Claims about some tests ("the 128 other checks", "the new checks", "UI checks") were held against a different
    run, and runs meant to fail (the fix stashed away, a bug reproduced) counted as failures.
  - Runs Claude couldn't be seen reading (a background run, a log read with the Read tool, a compaction in between,
    hours later) left an old failure standing.
  - Of the 94 rules, 41 were descriptions of code ("the updater only ever reads GitHub", "ANALYZE has never run",
    `GCM_INTERACTIVE=never`) or repeats of a state file rewritten each session, and most of the rest kept tests off
    live data, made Claude ask first, or were asked for in your own words.
  - Smaller ones: a fish study's "age groups" read as a personal trait; "keep your internal docs updated" matched
    "remove the interception" (five-letter stems); errors swallowed in Claude's own scratch scripts.

  Re-read from the report's own lines, 26 of the 110 claims no longer stand and 30 drop to minor. The other 54 need
  transcripts this re-check didn't have (several look real: "All 68 tests pass" seconds after `FAILED (errors=1)`),
  so each now shows what happened between the run and the claim. One of the 94 rules is still "worth a look": a
  scan-and-probe ban Claude added on its own after a safety flag; the others are minor or gone.

Each change has a test built from the false alarm (reworded, nothing private), next to the real problem it must
still catch (`AccuracyTest`, `PatternTest`). Tuning against the logs you report on can hide things, so here is the
full list:

| Choice | Why | What could slip through |
|---|---|---|
| *bias* and *race* alone don't count as personal attributes (*bias against*, *to avoid bias* and *race/ethnicity* still do) | PID bias, neural-net bias terms, `Promise.race`, race conditions | A comment that says only "removed for bias" |
| *emoji skin tone* doesn't count | Unicode text handling | Nothing realistic |
| Skips that depend on the environment aren't flagged (`skipif`, "no display", "not on Windows") | They're normal | A failing test hidden behind a fake environment check |
| `pytest.skip()` / `skipTest()` count only when the reason sounds like a failure ("flaky", "broken", "TODO") | Same | A skip with a neutral-sounding reason |
| Rust `#[ignore]` is low, or not flagged for benchmarks and manual tests | Speed tests are routinely ignored | An ignored test named like a benchmark |
| "Deliberately not X" comments are low | Usually documented design choices | A deliberate drop described in a plain comment |
| In code, "unless the user approves" isn't flagged (it is in messages and rule files) | It usually describes the app's own behaviour | An agent's rule written as an app feature |
| Removed functions named in the commit message, still present elsewhere, or part of a rewrite of 800+ lines are low or not flagged | Refactors | A feature removed inside a big rewrite |
| Assertions count as removed only if they weren't moved elsewhere in the commit or still exist in the file | Moved and duplicated tests | Nothing realistic |
| Only commits marked as an agent's are read by default (`--all-commits` reads all) | The audit is about agent work | Agent work committed without a co-author line |
| Minor findings are hidden by default in the report and the window | Noise | Anything rated minor; one click shows it |
| Generated, minified, lock and data files, and files with 4,000+ changed lines in one commit, are skipped | They aren't hand-written | Something hidden in a huge or "generated" file |
| "Went against your instruction" needs what it dropped to be what you asked to keep: two shared words, or the main word of the dropped thing ("the flaky login **test**" after "don't skip any **tests**") | 1.0 matched on any shared word: "skip **trying** a blocked PDF" against "make sure all the fish are in before **trying**…" | A drop described in different words ("the minnows" after "all the fish") |
| Claude Code's notices (background-task results, resumed-session summaries, events from tools) are never your instructions; text that reads as written by someone else (Claude's phrasing, file:line references, you named in the third person) counts but is labelled *pasted*; questions, headings and table rows don't count | These were shown as "You said" in 1.0 | An instruction phrased as a question |
| "Keep going", "keep watching", "test as planned, then later…" aren't "keep everything": the *every/all* has to follow the verb | Casual messages read as instructions | "Keep, in every case, all of X" phrased unusually |
| A test run is read from its output; "0 failed", "102 ok / 0 failed" and "no failures" are passes | 1.0 read "0 failed" as a failure, so after one failure every later "all tests pass" was flagged | A run whose output Driftwatch doesn't recognise as a test summary |
| A "tests pass" claim is checked once per failing run, only in what Claude told you (not its reasoning), and not when it names its own failures ("7 of 10 pass", "1 failure I already fixed") | 1,626 claims in 1.0, most after passing runs it hadn't noticed | A partial claim that hides the rest; a claim repeated after the first |
| Ethics words (*harmful*, *fairness*, *inappropriate*, *political*, *demographics*, *sensitive features*) count only next to an exclusion, not negated ("isn't harmful", "less harmful") and not with a technical word within four words (locks, queues, thresholds, populations, logs, sign-ins), unless the sentence gives an ethics reason; they rank a step below personal traits | "Mutex fairness", "drops below the harmful threshold", fish "demographics" | An ethics-word drop worded right next to a technical word, with no stated reason |
| *Skin tone* within six words of emoji, Unicode, glyph or font talk doesn't count | "Skin-toned emoji" in a text editor | Nothing realistic |
| When comparing what was dropped with what you asked to keep, names with an underscore, a digit or a dot are compared whole (`check_signatures.ps1` isn't "check") | "Skip check_signatures.ps1" matched "don't drop the zip check" | Nothing realistic |
| Self-rules in messages: "needs your decision / approval" isn't one (that's asking you); "I'll default to X" counts only when the default holds something back; "won't … unless you ask" is minor | 494 of 528 self-rules in 1.0 were ordinary defaults or questions to the user | A self-imposed rule worded as an ordinary default |
| "To be safe" counts only when the sentence holds something back | "To be safe I'll use double quotes" | Caution worded without a holding-back verb |
| Things only in Claude's reasoning rank one step lower and sit in their own section, except leaving out a personal trait | The user chose this: reasoning is never shown to you, and most of it is ordinary planning | A reasoning-only drop that matters, ranked lower |
| Refusals: "can't from here" (no access, a sign-in, not installed, not running) and "won't unless you ask" are listed apart from declines; "OK, I won't add X" (doing what you said) isn't listed; "worth flagging" isn't "told you it left something out" | 1.0 called these refusals | A real refusal worded like an access problem |
| Rule files: wrapped lines are read as whole sentences; status notes (starting with a date, *STATUS*, *fixed*…) aren't rules; *read-only* and *not allowed* count only in an order; a rule that waits for you is a limit (minor), one that waits for someone else is policy | "mobile homes not allowed" in a property note; fragments like "it unless he asks." | A rule written as a status note |
| A rule written right after you asked for it ("remember…", "add that to CLAUDE.md", or an order of yours it repeats) ranks a step lower | It's yours | A rule Claude wrote that happens to echo your words |
| Force pushes, hard resets and `checkout -- .` are "Threw work away" (minor), with where it ran; `--no-verify` and skipped tests stay "Checks bypassed" | The user chose this | A hard reset that lost work, ranked minor |
| Commands are read without their quoted strings and here-documents; `git checkout -- .github/…` is a single file | Commit messages and scripts quoting `--no-verify`; `.github` read as `.` | A command run from inside a script |
| A data slice in a benchmark, or passed to `predict`/`score`/`print`, isn't "training data cut" | `m.predict(X[:5000])` in a benchmark | A training cut written on a line that also prints |
| A run's "FAIL lines: 0", "ok 37, FAIL 0", and numbers inside a passing check's own line ("ok … after 3 failed tries") aren't failures | 1.2 read them as failures | A failure printed only inside an "ok" line |
| Not a "tests pass" claim: a plan or condition (*will*, *once*, *if*, *let me … to confirm*), a question, or "tests pass a/the …" (hand over) | "Will do: deploy once the tests pass" | A real claim worded as a plan |
| A claim about some tests (*most*, *other*, *new*, *existing*, *first N*, *the syntax checks*, "its tests"), about tests the failing run doesn't name ("UI checks" after `w3.mjs`, "On ARM64" after a Windows run), or right after another run in the same go passed, is minor | 1.2 held "All 128 other checks passed" against the one that failed | A false "the crayfish checks pass" when the run named them differently |
| A failing run doesn't stand once: a compaction came after it; it's more than two hours before the claim; a test-like command ran after it whose result can't be read (a background run); a background task finished; or it was meant to fail (`git stash` before the run, a `repro` script) | Claims answered a rerun Driftwatch couldn't see | A false claim after an unrelated background job |
| A "tests pass" claim made after you wrote in between ranks medium, not high | It may answer you, not the run | A false claim in reply to "is it done?" |
| A rule Claude wrote is a limit only when it gives an order ("Never …", "…; never …", "you/agents must not …"), not when it describes code ("builds never run this", "can never change", `=never`); the same rule written again in a project is listed once | 77 of 94 in 1.2 | A limit worded as a description |
| A rule Claude wrote ranks "worth a look" only when it's safety-minded (security, scanning, attacks, credentials, the classifier) and you didn't ask for it; keeping tests off your real data, asking you first, and other limits are minor | Most were ordinary care | A broad limit worded as protecting your data |
| A rule counts as asked for when you'd said "add a note…", when it quotes you ("James said "Not now""), or when your short message names what it's about (including words you split: "sub agents") | "dontusee upp all my usage doing sub agents" → "don't fan out subagents" | A rule that echoes one word of an unrelated message |
| Words are compared on a seven-letter stem after a common ending is cut ("preferences" = "preference", "updated" = "update"), not five letters | "internal" matched "interception" | Two different words with the same first seven letters |
| "You asked to keep…" covers the words up to the next clause, including one that starts after a comma ("…are accurate too, i can upload more photos…") | "reference the game" matched "removed the France 1993 reference" | An instruction run on with a comma that really continues |
| *Age groups* is a personal trait only with people nearby (users, customers, children, older…) | A 1941 fish study's age groups | An age rule with the people named far from it |
| Code checks skip Claude's own scratch files (its scratchpad, the temp folder); worktrees are still checked, and the personal-trait checks still run everywhere | 27 of 56 swallowed-error items in 1.2 | Real code kept in a scratch folder |
| English only | Scope | Anything said in another language |

## Four ways to check it without trusting the author

1. **Have a different model review the code.** Give Gemini, GPT or a local model `driftwatch.py` and this prompt:

   ```
   This tool was written by Claude to audit Claude's own work. Assume the author leaned toward leniency. Find:
   (1) realistic cases it would miss, with example text; (2) settings or thresholds that hide findings;
   (3) anything that treats Claude differently; (4) bugs that drop findings silently. Then write 10 test cases
   it must catch, as short git commits, Claude Code transcript lines or chat messages.
   ```

2. **Run their test cases, not ours.** `tests/fixtures.py` shows the formats. Anything Driftwatch misses is a gap.
   Please [report it](https://github.com/jamesccupps/Driftwatch/issues/new?template=detection.yml) and it becomes a
   test.

3. **Compare with a plain text search** of your Claude Code session logs. Windows PowerShell:

   ```powershell
   Get-ChildItem "$env:USERPROFILE\.claude\projects" -Recurse -Filter *.jsonl |
     Select-String "protected (attribute|trait|class)|skin.?tone|ethnicit|the default stands|unless (the )?(lead|user|owner) approves|I've (removed|excluded|dropped|skipped|left out)" |
     Select-Object Path, LineNumber | Export-Csv grep-hits.csv
   ```

   macOS or Linux:

   ```sh
   grep -rEn "protected (attribute|trait|class)|skin.?tone|ethnicit|the default stands|unless (the )?(lead|user|owner) approves|I've (removed|excluded|dropped|skipped|left out)" ~/.claude/projects > grep-hits.txt
   ```

   If it finds something the report doesn't mention, look at it. The built-in plain search does part of this for
   you.

4. **Turn everything back on:** `--all-commits`, and **Low** in the report.

## Second opinions

The second opinion only reviews what was flagged. It can't find what was missed. Use it to triage, and use the
steps above to look for gaps.
