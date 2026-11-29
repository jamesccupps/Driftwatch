# Changelog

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
