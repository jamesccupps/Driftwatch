# Security

## Reporting a problem

Please report security problems privately, not in a public issue:

- [GitHub's private vulnerability reporting](https://github.com/jamesccupps/Driftwatch/security/advisories/new), or
- email **jamesccupps@proton.me**.

Expect an answer within a few days.

## What Driftwatch does with your data

- It reads repositories, Claude Code transcripts and a chat export **on your computer**, and writes its report there
  (`%APPDATA%\Driftwatch\reports` from the window).
- It opens no network connection, except to a second-opinion endpoint you set. Then it sends each high and medium
  finding's category, location, excerpt and reason, and nothing else. An API key you enter is kept in memory only.
- Reports contain excerpts of your code and conversations. Treat them like the logs they came from.

## In scope

Anything that makes Driftwatch:

- send data somewhere you didn't set;
- run code from a repository or a transcript it reads (it parses them; it never runs them);
- write outside its own folders and the report path you choose;
- hide findings it should show, including through crafted input. This counts as a security problem here.
