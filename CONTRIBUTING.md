# Contributing

Issues and pull requests are welcome.

## The most useful report

**A missed finding or a false alarm.** Use the
[detection form](https://github.com/jamesccupps/Driftwatch/issues/new?template=detection.yml) with:

- a short excerpt (an agent's message, a commit diff, a rule line);
- whether Driftwatch flagged it;
- whether it should have.

Each one becomes a test in `tests/`, so it stays fixed.

## Rules for changing a check

- **Never weaken a check to silence a finding without a test.** Add the false alarm to `PatternTest` or the fixtures
  first, then narrow the pattern. If the change lowers what Driftwatch reports, add it to the table in
  [REVIEW.md](REVIEW.md).
- **A new check comes with a case it catches and a case it leaves alone.**
- **Standard library only.** No runtime dependencies, so the single file can be read end to end.
- **Nothing goes online** except the second opinion the user sets up.

## Running it

```sh
python -m unittest discover -s tests -v
python driftwatch_gui.py --demo
python driftwatch.py --repos . --all-commits --open
```

Commits use plain English subjects. Releases:

1. Bump `VERSION` in `driftwatch.py` and `version` in `pyproject.toml`.
2. Add a `CHANGELOG.md` entry and `release-notes/vX.Y.Z.md`.
3. Tag `vX.Y.Z`. The release workflow does the rest.
