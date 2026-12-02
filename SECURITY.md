# Security

## Reporting a problem

Please report security problems privately, not in a public issue:

- [GitHub's private vulnerability reporting](https://github.com/jamesccupps/Driftwatch/security/advisories/new), or
- email **jamesccupps@proton.me**.

Expect an answer within a few days.

## What Driftwatch does with your data

- It reads repositories, Claude Code transcripts and a chat export **on your computer**, and writes its report there
  (`%APPDATA%\Driftwatch\reports` from the window).
- It opens no network connection, except to a second-opinion endpoint you set, and to GitHub when it checks for a new
  version (Help → Check for updates, or at start if you turn that on). The second opinion gets each high and medium
  finding's category, location, excerpt and reason, and nothing else; an API key you enter is kept in memory only.
  The update check sends nothing but its requests.
- An update is installed only if its SHA-256 matches the release's `SHA256SUMS.txt`, Windows says it's validly
  signed by the same publisher as the copy that's running, and its version resource is the release's version (see
  `driftwatch_update.py`). For the zip's folder build, the signed `Driftwatch.exe` also lists a SHA-256 of every file
  beside it, and the update is installed only if what was unpacked matches
  ([REVIEW.md](REVIEW.md#a-third-outside-review-141)).
- Reports contain excerpts of your code and conversations. Treat them like the logs they came from.

## Releases

The Windows downloads are built on GitHub Actions and signed by James Cupps through Azure Artifact Signing. Before a
release is signed, its unsigned build is sent to VirusTotal (the program only, never anything of yours): a major engine
flagging it stops the release, and the owner reads the verdict before approving the signing. The published files are
checked again, and the result is the last line of the release notes.

## Outside reviews

Other AI models review the code: Google's Gemini read 1.3.0 in full and reviews every change since before it's
released; another model read 1.1.0. [REVIEW.md](REVIEW.md#outside-reviews)
lists every point and what was done about it, and [reviews/](reviews/) holds the latest reviews' full text. They're
reviews by AI models that the maintainer ran, not a security firm's audit. A real audit, or your own reading, is
welcome: report what you find as above.

## In scope

Anything that makes Driftwatch:

- send data somewhere you didn't set;
- run code from a repository or a transcript it reads (it parses them; it never runs them);
- write outside its own folders and the report path you choose;
- hide findings it should show, including through crafted input. This counts as a security problem here.
