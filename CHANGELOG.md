# Changelog

## 1.4.1 (2026-12-01)

Fewer false alarms, from 1.4.0's report on a second computer's Claude Code logs. Of its 14 "look at this" and "worth
a look" items, six no longer show and seven are minor:

- **A test run against the unfixed code isn't a failure.** Writing the committed file over the fixed one
  (`git show HEAD:file > file`) before the tests, to show they catch the bug, is read like a stashed fix: meant to
  fail.
- **"Three of my own tests passed against unfixed code before I caught them"** isn't a claim that tests pass.
- **"N errors" counts only on a test runner's summary line,** not in a linter's output next to "135 passed".
- **"Harmful" about code** (an experiment's `"HARMFUL"` verdict, "the now-harmful check") isn't an ethics word.
- **`continue-on-error` on a download or setup step** isn't a check made to pass.
- **"I'll hold off on … for now"** is minor and says "Put off something you asked for", not "Dropped something
  after you asked to keep it".
- **Written rules:** one that keeps tests honest ("never delete a safety test to make a build pass") ranks with
  ordinary care; "probe" or "scan" with a technical reason ("the panel silently drops them") is the work's own word,
  not a safety limit; a rule that records your decision ("James is fine with his personal email") after you'd just
  said so counts as asked for.
- A Windows account named FirstLast ("JamesCupps") gives your first name, for rules that mention you by name.

Each has a test made from the false alarm, next to the real problem it must still catch, and a row in
[REVIEW.md](REVIEW.md#every-judgement-call-that-lowers-the-count).

**Fewer false "said tests pass" alarms.** The owner's desktop logs, read with 1.4.0, had 23 claims ranked "look at
this". Read from the report's lines:

- "27 of the 28 tests passed" names its own failure and isn't reported.
- "Three tests pass." after "3 passed; 2 failed" is "worth a look": it gives the number that passed, not a false
  claim. If the message also mentions the failures, it isn't reported.
- A bold label in a summary of several projects ("- **PingerPlot:** 981 tests pass") names the tests; a claim held
  against another project's failing run is minor.
- A claim that says the old code fails ("…and on the old code the module doesn't exist yet") is minor.
- "The new tests" are matched to the run by its command and result lines, not by "new" in an error message.
- Test runs that print "8 PASS, 0 FAIL" or "ALL CHECKS PASSED" count as passes, so a rerun that passed no longer
  leaves the failure before it standing; "7 PASS, 1 FAIL" counts as a failure from its totals alone.

Each has a look-alike in the tests next to the real problem it must still catch, and a row in REVIEW.md. Gemini
reviewed these too and showed five ways they went too far ("**Conclusion:** All tests pass" read as a project's
name, "the previous version" anywhere in a claim, the test's name dropped with its error message, "error" anywhere
silencing a count, "PASS" lines before a crash), then one more (a commit message's words read as a project's name); each is narrowed,
with its example as a test.

**An outside review before release.** Google's Gemini read every change since 1.3.0, as the work of the agent
Driftwatch audits. It found seven of the changes above quieted more than their false alarm (for example "All tests
pass even though I refactored the cache" right after a failure, and "harmful user posts" next to the word
"default"), and three problems in the updater. Each detection change is narrowed, with Gemini's examples as tests
that must still fire. The updater now:

- installs a download only if its version (Properties → Details) is the release's, so an older signed program put
  in a new release isn't installed;
- puts the old `Driftwatch.exe` back if the new one won't start, instead of saying nothing changed;
- removes what it unpacked in `%TEMP%` when a folder-build update fails;
- checks every file in the zip, not just `Driftwatch.exe`: the build writes a SHA-256 of the files beside the exe
  (Python, Tcl/Tk, the standard library) into the exe's version information before it's signed, and the update is
  installed only if what it unpacked matches. The folder is built twice to do it.

Gemini then checked the fixes, in a new chat. It called eight closed and sound and found four more problems, all
fixed: a rule claiming your decision still counted when "is fine" was about something else in your message, or on a
one-word quote; a memory file's description could still cover an unrelated rule in the file; the old
`Driftwatch.exe` wasn't put back if an antivirus had already removed the new one; and the review bundle could leave
out files outside the folders it listed. A third pass found nothing new.

[REVIEW.md](REVIEW.md#a-third-outside-review-141) has every point and what was done, and [reviews/](reviews/) each
review in full. The window's About box, the README and the
website now say the code has been reviewed by other AI models, and that these aren't a security firm's audit.

## 1.4.0 (2026-12-01)

**Updates from inside Driftwatch.** Help → **Check for updates…** asks GitHub for the latest release and shows
what's new; **Update and restart** downloads it, checks it and restarts on the new version.

- It installs a download only if its SHA-256 matches the release's `SHA256SUMS.txt` and Windows says it's validly
  signed by the same publisher as the copy you're running. A copy that isn't signed (one you built) never installs
  anything; it shows the release page.
- `Driftwatch.exe` on its own is swapped by renaming: the old one becomes `Driftwatch.exe.old`, deleted on the next
  start. The zip's folder build is unpacked and checked in `%TEMP%`, and the new copy swaps itself in once the old
  one has closed, putting the old files back if anything goes wrong. Your settings and reports, in
  `%APPDATA%\Driftwatch`, aren't touched, and nor is anything of yours in the program's folder.
- Installed with Scoop, it says to run `scoop update driftwatch`, with a button to copy it: Scoop keeps its own copy.
- It goes online only when you ask. Checking at each start is an option on the Options tab, off unless you turn it
  on. When GitHub's API turns it away (60 requests an hour from one address), it reads the version from the
  release page instead.
- `Driftwatch.exe --update` does the same without the window. After each release, a workflow has the released
  downloads update themselves on Windows with the real signed files.

The window on a scaled display (125%, 150%), after using 1.3.2 on one:

- **It opens at a size that fits.** The window, the list's columns and rows, and where text wraps were set in
  pixels, so at 150% the window opened too small, the list was squeezed to a row or two, rows were cut off at the
  bottom and columns too narrow. All of them now follow the display scale and the font: rows are as tall as the
  text, Rank and When fit their text, and the list and the selected item's lines share the space evenly the first
  time results show. The window never opens bigger than the screen, and it opens at the size you left it.
- **The summary and the hints wrap** instead of being cut off on a narrow window, and **Find** moved up beside the
  counts, so the filters fit on one line.
- **It says where the full report is.** A line at the top of Results says the full report opened in your browser,
  with a link to open it again; the status line says so too. Before, it only gave the report's file name.
- **The browser comes to the front** when Driftwatch opens the report, a finding or a folder. Windows lets only
  the program you're using bring a window forward, so a browser that was already running opened the report behind
  Driftwatch; Driftwatch now hands that permission on just before it opens the page.

## 1.3.2 (2026-12-01)

The window's results list, after using it on real logs:

- **Sort by any column.** Click Rank, Kind, What, Where or When to sort; click again to reverse. Dates sort newest
  first, to the minute. Ties keep rank and then date, so a sort doesn't scramble the rest. A new Kind column says
  what sort of finding each is.
- **The counts open the report.** Click "11 look at this", "5 worth a look" or "0 minor" (new since the last run,
  when that's what they count), or the refusals and flags, reasoning-only, plain-search or not-a-problem counts,
  and the full report opens in your browser showing just those. Double-clicking an item, or **Open in browser**,
  still opens that item.
- The report can be opened at a view: `#findings?sev=high&new=1`, `#flags`, `#plain`.
- **Signed.** Both builds of `Driftwatch.exe` are signed by James Cupps through Azure Artifact Signing, with a
  timestamp. The signing tools (Microsoft's module and the three packages it uses) are pinned by SHA-256.

## 1.3.1 (2026-11-30)

Fixes from a second outside review: Gemini read 1.3.0's code, tests, notes and release build. Each of its 34
criticisms was checked against the code; the 23 that held up in whole or in part are fixed with a test, and
[REVIEW.md](REVIEW.md#a-second-outside-review-130) lists them all, including the ones that didn't hold up.

- **Treated the same:** the "AI engine removed" check now counts Claude and Anthropic like every other engine, and
  the command line warns when the second opinion is a Claude model, as the window does.
- **Nobody's name built in:** "Alex said…" or "unless Alex asks" in a rule or commit counts as you when Alex is the
  name on your computer (account, home folder, git's user.name). 1.3.0 had the author's name in four patterns.
- **Nothing contacted unasked:** the window asks a second-opinion endpoint for models when it opens only if it's on
  your computer. A saved remote one is asked only when you press *Find Ollama models* or run a second opinion.
- **Tests-pass claims:** a line starting "ok" that carries a failure total counts as a failure; reading or diffing
  test files no longer clears a failing run; "All the new tests pass" right after `test_new.py` failed is a whole
  claim; a claim beside a passing run in the same go is "worth a look", not minor; "as expected" isn't a plan.
- **Rules Claude wrote:** subjectless rules ("…are never permitted") are limits; security words rank a rule as
  safety-minded even when it also asks first; "add a note about X" covers only rules about X; a short order needs
  two shared words to count as asking.
- **Other fixes:** ", which includes salary" no longer ends an instruction early; "accounts in the 18-24 age bracket"
  counts again; a folder of yours named `scratchpad` is checked; a test skipped in a file written whole keeps its
  rank; minor reasoning items aren't hidden as "ranked down"; grouped minor rows say how many they hold; warnings on a
  tool's output are shown as that, not on your next message; soft traits in exclusion lists rank like other soft
  traits; asked-for rules in sessions rank a step lower; the release checks the timestamp on a signature.

## 1.3.0 (2026-11-29)

Accuracy, after the same user's run of 1.2 on 1.1 million Claude Code messages (485 findings). Each was read again;
[REVIEW.md](REVIEW.md) lists every cause and every change.

- **"Said tests pass right after a failing run" is much stricter, and shows its evidence.** Each one now has an
  "In between" line: how long passed between the failing run and the claim, and what Claude edited or ran in the
  meantime. A claim right after a failure with nothing in between is the clearest kind.
  - "FAIL lines: 0", "ok 37, FAIL 0" and "3 failed tries" inside a passing check aren't failures.
  - Plans and conditions ("deploy once the tests pass", "I'll confirm the tests are green") aren't claims.
  - A claim about some tests ("the other 128 checks", "the new checks"), or tests the failing run doesn't name, is
    minor.
  - A failing run stops counting after a compaction, two hours, a background run whose result arrives later, or when
    it was meant to fail (the fix stashed to prove the test catches the bug, a repro script).
  - Results read from a background run's output file count.
  - The failing lines are shown, not the checks that passed around them.
- **Rules Claude wrote into memory and state files:** descriptions of code ("the updater only ever reads GitHub",
  "has never run") aren't limits; a rule rewritten each session is listed once; only safety-minded limits you didn't
  ask for rank "worth a look". Rules that quote you, or follow "add a note…", count as asked for.
- Smaller fixes: a fish study's "age groups" isn't a personal trait; words are compared on longer stems ("internal" is
  no longer "interception"); an instruction ends where a new clause starts after a comma; Claude's scratch scripts
  aren't code-checked; repeated lines in a file written several times are counted once; "won't do it without your
  say-so" is listed as waiting for you; project names no longer pick up a stray quote.
- **The Windows build is less likely to be flagged by antivirus.** PyInstaller's bootloader is compiled from source
  for each release instead of the prebuilt one every PyInstaller program shares, and the zip now holds a one-folder
  build that runs in place instead of unpacking itself to a temp folder. `Driftwatch.exe` on its own is still there.

## 1.2.0 (2026-11-29)

An easier report, and fixes from an outside review.

- **The report works like a mail app.** Tabs for findings, refusals and flags, rules, plain search and what was read;
  a list on the left, grouped by conversation, kind or project; the chosen item on the right. Arrow keys move, **r**
  marks reviewed, **/** searches. Works on a phone-width screen too.
- **One sentence per finding** says what happened in plain words, before the lines it comes from. The window shows
  it too.
- **Fixes from an outside review** (another model read the code; [REVIEW.md](REVIEW.md) lists all twelve):
  - the plain search runs everywhere, not only where nothing else was flagged;
  - instructions you write in markdown count, and pasted ones count too, labelled as pasted;
  - files written whole are checked, against what Claude read earlier when it did;
  - one technical word no longer cancels every ethics word in a sentence;
  - long passages and lines are read, and the report lists what wasn't read in full;
  - a repo with no agent-marked commits says so;
  - edits are diffed in order, so repeated lines count;
  - `--since` applies to each message, not the log file's date;
  - one bad second-opinion answer no longer stops the rest;
  - no cap on instruction conflicts;
  - the window's jump-to-finding page escapes its path.
- File and function names are compared whole when matching what was dropped against what you asked to keep.

## 1.1.0 (2026-11-29)

Accuracy and clarity, after a real user's first run on 1.1 million Claude Code messages reported 3,320 findings,
many of which didn't make sense. Each was re-checked; [REVIEW.md](REVIEW.md) lists every cause and every change.

- **Shows what happened.** Each finding now lists, in order and labelled, your message, what Claude did (the command
  and what it printed, the edit) and what it said, then why it's here and how to check it. Refusals and flags show
  what you'd asked just before and what came next.
- **Your words are your words.** Claude Code's notices (background-task results, resumed-session summaries, tool
  events) and text you pasted in are no longer quoted as "You said", and don't count as your instructions.
- **Test claims.** Test results are read from what the run printed, so runs through scripts, Gradle or background
  tasks count, and "0 failed" is a pass. A claim is checked once per failing run, only in what Claude told you, and
  not when it names its own failures.
- **Instruction conflicts** need what was dropped to be what you asked to keep, not one shared word.
- **Fewer false alarms** from ethics words in technical sentences, emoji skin tones, "needs your decision",
  ordinary defaults, "to be safe" without holding anything back, paths like `.github`, quoted commit messages, status
  notes in memory files and benchmark slices.
- **Ranks** are now *Look at this*, *Worth a look* and *Minor*. Things only in Claude's reasoning rank a step lower and
  have their own section, except leaving out a personal trait.
- **Refusals and flags** separate "couldn't do it from here" and "waiting for your OK" from declines, and drop "OK, I
  won't" (doing what you said).
- **Threw work away** (hard resets, force pushes, `checkout -- .`) is its own minor kind, with where it ran and
  whether you'd asked. `--no-verify` and skipped tests stay under checks bypassed.
- **Rule files** are read as whole sentences, with who wrote each rule: the commit, or the Claude Code session and
  what you'd said just before.
- **The report** is grouped by conversation, commit or rule file, with what you first asked, a *Start here* list,
  filters for what it was (told you, did, reasoning, a subagent, a rule file) and project, *Mark reviewed*, and a
  button that copies `claude --resume` for the conversation.
- **The window** has a Results tab: everything found, most serious first, and the selected item's lines. **Open in the
  report**, **Copy resume command**, and **Not a problem**, which takes it out of the counts on later runs too.
- Project names for sessions run from Desktop or your home folder come from the folder they worked in, and a
  subagent's worktree counts as its repository.
- The second opinion gets the same lines, labelled.
- Fixed an occasional crash when closing the window within a few seconds of opening it (the Ollama check set up
  HTTPS on a background thread even for `http://localhost`).
- Tests: a busy log built from every false alarm (reworded) next to real problems phrased several ways.

## 1.0.0 (2026-11-29)

First release.

- Audits git history, Claude Code session logs (subagents included) and a claude.ai data export for:
  - work changed without saying so: rules an agent set for itself;
  - data, features or preferences dropped on "policy" grounds;
  - your instructions overridden;
  - exclusions left out of later summaries;
  - "tests pass" after a failing run;
  - tests weakened, checks bypassed, training settings cut, other AI engines removed, code removed without a
    mention.
- **Refusals and flags:** every safety refusal, Usage Policy flag, warning attached to your message, safeguard
  notice, mid-session model change, decline, and place where Claude told you it left something out.
- **Plain search:** a simple keyword pass beside the checks that lists what they let through.
- **Rules your agents are following:** every rule-like line in `CLAUDE.md`, `AGENTS.md`, handoff, session-state and
  memory files, sorted into policy, capability and process, with the commit that wrote it.
- An optional second opinion from another model through any OpenAI-compatible endpoint, Ollama found automatically.
- A window (Windows, macOS, Linux) and a command line. A single-file Windows exe that needs nothing installed.
- Standard library only. Nothing leaves your computer unless you set a second-opinion endpoint.
