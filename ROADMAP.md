# Roadmap

- **Code signing** as James Cupps through Azure Artifact Signing, like the other apps. The workflow is ready
  (`release.yml`'s sign job); it turns on once Azure has a federated credential for this repository.
- **PyPI** (`pipx install driftwatch-audit`). The workflow is ready (`pypi.yml`); it turns on once the PyPI project
  trusts it.
- **Plan against code:** compare an agent's stated plan with what it built, for the Astropulse-style complaint
  ("described one method, built another"). This probably needs a second model.
- **Other agents' logs:** Codex, Gemini CLI and Cursor transcripts, as their formats settle.
- **Patterns in other languages.**
- **A `.driftwatchignore`** for vendored code, listed in the report so it can't hide anything quietly.
