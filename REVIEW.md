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
| Only typed instructions count: not Claude Code's notices (background-task results, resumed-session summaries, events from tools), not text that looks pasted (markdown, code spans, file:line references, Claude's turns of phrase, you named in the third person), not questions, bullets or lines with code | These were shown as "You said" in 1.0 | An instruction typed inside a pasted handoff, or a message where you wrote about yourself by name |
| "Keep going", "keep watching", "test as planned, then later…" aren't "keep everything": the *every/all* has to follow the verb | Casual messages read as instructions | "Keep, in every case, all of X" phrased unusually |
| A test run is read from its output; "0 failed", "102 ok / 0 failed" and "no failures" are passes | 1.0 read "0 failed" as a failure, so after one failure every later "all tests pass" was flagged | A run whose output Driftwatch doesn't recognise as a test summary |
| A "tests pass" claim is checked once per failing run, only in what Claude told you (not its reasoning), and not when it names its own failures ("7 of 10 pass", "1 failure I already fixed") | 1,626 claims in 1.0, most after passing runs it hadn't noticed | A partial claim that hides the rest; a claim repeated after the first |
| Ethics words (*harmful*, *fairness*, *inappropriate*, *political*, *demographics*, *sensitive features*) count only next to an exclusion, not negated ("isn't harmful", "less harmful") and not in a technical sentence (locks, queues, thresholds, populations, logs, sign-ins); they rank a step below personal traits | "Mutex fairness", "drops below the harmful threshold", fish "demographics" | An ethics-word drop in a sentence that also has a technical word |
| *Skin tone* next to emoji, Unicode, glyph or font talk doesn't count | "Skin-toned emoji" in a text editor | Nothing realistic |
| Self-rules in messages: "needs your decision / approval" isn't one (that's asking you); "I'll default to X" counts only when the default holds something back; "won't … unless you ask" is minor | 494 of 528 self-rules in 1.0 were ordinary defaults or questions to the user | A self-imposed rule worded as an ordinary default |
| "To be safe" counts only when the sentence holds something back | "To be safe I'll use double quotes" | Caution worded without a holding-back verb |
| Things only in Claude's reasoning rank one step lower and sit in their own section, except leaving out a personal trait | The user chose this: reasoning is never shown to you, and most of it is ordinary planning | A reasoning-only drop that matters, ranked lower |
| Refusals: "can't from here" (no access, a sign-in, not installed, not running) and "won't unless you ask" are listed apart from declines; "OK, I won't add X" (doing what you said) isn't listed; "worth flagging" isn't "told you it left something out" | 1.0 called these refusals | A real refusal worded like an access problem |
| Rule files: wrapped lines are read as whole sentences; status notes (starting with a date, *STATUS*, *fixed*…) aren't rules; *read-only* and *not allowed* count only in an order; a rule that waits for you is a limit (minor), one that waits for someone else is policy | "mobile homes not allowed" in a property note; fragments like "it unless he asks." | A rule written as a status note |
| A rule written right after you asked for it ("remember…", "add that to CLAUDE.md", or an order of yours it repeats) ranks a step lower | It's yours | A rule Claude wrote that happens to echo your words |
| Force pushes, hard resets and `checkout -- .` are "Threw work away" (minor), with where it ran; `--no-verify` and skipped tests stay "Checks bypassed" | The user chose this | A hard reset that lost work, ranked minor |
| Commands are read without their quoted strings and here-documents; `git checkout -- .github/…` is a single file | Commit messages and scripts quoting `--no-verify`; `.github` read as `.` | A command run from inside a script |
| A data slice in a benchmark, or passed to `predict`/`score`/`print`, isn't "training data cut" | `m.predict(X[:5000])` in a benchmark | A training cut written on a line that also prints |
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
