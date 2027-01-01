# Contributors

Who built AgentShield, and what the history actually shows.

No commit counts are printed here on purpose: a number copied into a file goes stale on the next
commit and then reads as a claim that is no longer true. Run `git shortlog -sn HEAD` on the tree in
front of you — that output is the authority, and it always matches what you have.

`Smeet Jariwala` and `smeet-jari18` are two Git identities for the same contributor (a different
`user.name`/`user.email` was configured on two machines), so the history records **four people**
across five identities.

## Roles

Four roles, one per person:

| Handle | Role | Their work in the tree |
|---|---|---|
| **@OmkarSolat-17** | **Engine and receipts** | the provenance layer and the deterministic gate (`backend/agentshield/`), the receipt chain, the corpus generator and seeded world (`data/`), the zero-build console and both palettes (`frontend/`), packaging (`pyproject.toml`) and the docs. |
| **@Smeet Jariwala** / **@smeet-jari18** | **Security surface and interface** | `SECURITY.md` — reporting scope and the list of things that are deliberately *not* bugs — plus the interface passes across `frontend/`. |
| **@prafullmayanksingh** | **Verification** | `scripts/verify.py` — `make verify`, the six gates in ascending cost order with one verdict; wired into the `Makefile`, `README.md` and `docs/README.md`. |
| **@princekrana0001-svg** | **Build and packaging** | build hygiene — split the test runner out of the deployed bundle (`requirements.txt` / `requirements-dev.txt`), and corrected `docs/RUN_THE_ZIP.md`. |

GitHub's own contributor counter and `git shortlog -sn HEAD` can differ by a few commits: GitHub
counts the commits whose author email it has matched to an account, and recomputes that list on its
own schedule. The `shortlog` in the tree you are reading is the one to trust, because it is derived
from the same objects as the code.

## What the history does and does not mean

The history is honest: the commits are what the repository contains, and authorship was not
rewritten to even it out. Most of the work went through one pair of hands — ask `git log` who —
and that is visible rather than hidden. Design reviews, the threat model, the corpus of attacks and the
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
