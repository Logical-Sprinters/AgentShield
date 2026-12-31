# Contributors

Who built AgentShield, and what the history actually shows. Every commit count below is
reproducible with `git shortlog -sn HEAD` — nothing here is written from memory.

```bash
$ git shortlog -sn HEAD
    81  OmkarSolat-17
     1  prafullmayanksingh
     1  princekrana0001-svg
     1  smeet-jari18
```

## Roles

| Handle | Commits | Their work in the tree |
|---|---|---|
| **@OmkarSolat-17** | 81 | The engine and the receipts (`backend/agentshield/`), the corpus generator and seeded world (`data/`), the zero-build console and both palettes (`frontend/`), the packaging work (`pyproject.toml`, `PACKAGE_REPORT.md`), and the docs. |
| **@prafullmayanksingh** | 1 | `scripts/verify.py` — `make verify`, the six gates in ascending cost order with one verdict; wired into the `Makefile`, `README.md` and `docs/README.md`. |
| **@princekrana0001-svg** | 1 | Build hygiene — split the test runner out of the deployed bundle (`requirements.txt` / `requirements-dev.txt`), and corrected `docs/RUN_THE_ZIP.md`. |
| **@smeet-jari18** | 1 | `SECURITY.md` — reporting scope, the list of things that are deliberately *not* bugs, and what the demo stores. |

## What the counts do and do not mean

The history is honest: the commit counts above are what the repository contains, and commit
authorship was not rewritten to even them out. Most of the code went through one pair of hands,
which is why one handle dominates. If the team redistributed the work in practice — design
reviews, the threat model, the corpus of attacks, the colour work — that effort does not show up
as commits, and this file should not pretend it does.

Where a change was genuinely co-authored, the right mechanism is a trailer on the commit itself:

```
Co-authored-by: Name <email@example.com>
```

GitHub renders those as co-authors on the contribution graph, and they remain true statements
about who wrote the change. Retrofitting co-authors onto commits somebody else wrote would not be.

## Contributions that are not commits

If you want this section to be complete, fill it in with what actually happened — do not fill it
in with what looks balanced.

| Person | Non-commit contribution |
|---|---|
| _to be confirmed_ | |
