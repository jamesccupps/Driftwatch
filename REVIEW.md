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

These were tuned against real repositories, about 3,800 commits, to cut false alarms. Each cut was aimed at false
alarms that were read and confirmed. All 28 of the first version's "high" findings, for example, were things like PID
"BIAS" settings and `Promise.race`. Not every suppressed low item was read, and tuning on the same repositories you
report on can hide things. So here is the full list:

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
| Low findings are hidden by default in the report | Noise | Anything rated low; one click shows it |
| Generated, minified, lock and data files, and files with 4,000+ changed lines in one commit, are skipped | They aren't hand-written | Something hidden in a huge or "generated" file |
| "Went against your instruction" needs your instruction and its later statement to share a word | Precision | A reworded exclusion ("ignored hue" after "keep skin tone") |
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
