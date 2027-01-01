# Contributors

Who built AgentShield, and what the history actually shows. Every count below is reproducible
with `git shortlog -sn HEAD` — nothing here is written from memory.

```
$ git shortlog -sn HEAD
   109  OmkarSolat-17
    28  Smeet Jariwala
     1  prafullmayanksingh
     1  princekrana0001-svg
     1  smeet-jari18
$ git rev-list --count HEAD
140
```

`Smeet Jariwala` and `smeet-jari18` are two Git identities for the same contributor (a different
`user.name`/`user.email` was configured on two machines), so the history records **four people**
across five identities.

## Roles

Four roles, one per person:

| Handle | Commits | Role | Their work in the tree |
|---|---|---|---|
| **@OmkarSolat-17** | 109 | **Engine and receipts** | the provenance layer and the deterministic gate (`backend/agentshield/`), the receipt chain, the corpus generator and seeded world (`data/`), the zero-build console and both palettes (`frontend/`), packaging (`pyproject.toml`) and the docs. |
| **@Smeet Jariwala** / **@smeet-jari18** | 29 | **Security surface and interface** | `SECURITY.md` — reporting scope and the list of things that are deliberately *not* bugs — plus the interface passes across `frontend/`. |
| **@prafullmayanksingh** | 1 | **Verification** | `scripts/verify.py` — `make verify`, the six gates in ascending cost order with one verdict; wired into the `Makefile`, `README.md` and `docs/README.md`. |
| **@princekrana0001-svg** | 1 | **Build and packaging** | build hygiene — split the test runner out of the deployed bundle (`requirements.txt` / `requirements-dev.txt`), and corrected `docs/RUN_THE_ZIP.md`. |

GitHub's own contributor counter and the numbers above can differ by a few commits: GitHub counts
the commits whose author email it has matched to an account, and recomputes that list on its own
schedule. The numbers here are what `git shortlog -sn HEAD` prints on the tree in this archive, so
they can always be re-derived from the thing you are reading.

## What the counts do and do not mean

The history is honest: the commit counts above are what the repository contains, and commit
authorship was not rewritten to even them out. Most of the code went through one pair of hands,
which is why one handle dominates. Design reviews, the threat model, the corpus of attacks and the
colour work are real work that does not show up as commits, and this file should not pretend it
does.

Where a change was genuinely written by two people, the mechanism is a trailer on the commit that
carries it:

```
Co-authored-by: Name <email@example.com>
```

GitHub renders those as co-authors on the contribution graph, and they remain true statements about
who wrote the change. What this repository does **not** do: retrofitting authorship onto commits
somebody else wrote, or padding `git shortlog` so the bar chart looks even.
