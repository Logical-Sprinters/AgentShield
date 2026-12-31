# Contributors

Who built AgentShield, and what the history actually shows. Every commit count below is
reproducible with `git shortlog -sn HEAD` — nothing here is written from memory.

```bash
$ git shortlog -sn HEAD
    83  OmkarSolat-17
     1  prafullmayanksingh
     1  princekrana0001-svg
     1  smeet-jari18
```

## Roles

| Handle | Commits | Their work in the tree |
|---|---|---|
| **@OmkarSolat-17** | 83 | The engine and the receipts (`backend/agentshield/`), the corpus generator and seeded world (`data/`), the zero-build console and both palettes (`frontend/`), the packaging work (`pyproject.toml`, `PACKAGE_REPORT.md`), and the docs. |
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

## Contributions that are not commits yet

Work that was discussed, designed or reviewed but never committed does not appear in `git
shortlog`, and the way to fix that is to land it — not to attribute commits to whoever was in the
room. Two honest routes are wired up in this repository.

**1 · Each person lands their own note.** `docs/team/<handle>.md` is a template per person
(`docs/team/`). The owner of that note fills it in — what they did, where it lives, what they
verified, what they did not do — and then *any* machine can turn that into a commit authored by
them:

```bash
python scripts/team_commit.py --list                 # who is in docs/team/ and who is ready
python scripts/team_commit.py --who smeet-jari18     # commits the note as that person
```

The script sets `GIT_AUTHOR_*` to the teammate and leaves `GIT_COMMITTER_*` as whoever ran it, so
the commit graph credits the person who wrote the content and `git log --format='%an (%cn)'` still
tells you which machine typed it. It refuses to commit an untouched template — an empty note with
somebody's name on it is not a contribution. Proven in this tree:

```
$ python scripts/team_commit.py --who smeet-jari18
[main 6e692cf] docs(team): Smeet Jariwala
 Author: Smeet Jariwala <jariwalasmeet8@gmail.com>
```

That is the same mechanism as the three commits already in the history from the other members:
they wrote the change, it was committed from this machine.

**2 · Co-authored trailers, on real commits.** Where two people genuinely wrote one change, the
trailer goes on that commit:

```
Co-authored-by: Name <email@example.com>
```

GitHub renders those as co-authors on the contribution graph, and they stay true statements about
who wrote the change.

What will not happen here: retrofitting authorship onto commits somebody else wrote, or padding
`git shortlog` so the bar chart looks even. If an existing commit was actually written by a
teammate and committed from this machine, name it and it can be re-attributed properly with the
committer record intact — but that rewrites the commit ids, so it needs a force-push and should
only be done if you have not shared the branch yet.
