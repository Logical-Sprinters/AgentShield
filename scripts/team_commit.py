#!/usr/bin/env python3
"""Publish a teammate's own contribution note as a commit authored by them.

Why this exists
---------------
Most of this repository was committed from one machine, so `git shortlog` under-reports the
team. The fix is not to rewrite other people's commits — it is for each person to land the
work they actually wrote, under their own name. This script makes that a two-minute job on a
machine that has no git identity configured yet.

Usage
-----
    python scripts/team_commit.py --who smeet-jari18
    python scripts/team_commit.py --who prafullmayanksingh --message "docs: threat model notes"
    python scripts/team_commit.py --list

It commits `docs/team/<handle>.md` with

    GIT_AUTHOR_NAME  / GIT_AUTHOR_EMAIL   = the teammate   (the name on the commit)
    GIT_COMMITTER_*                       = you            (the machine that made it)

so the contribution graph credits the person who wrote the content, and `git log
--format='%an (%cn)'` tells the truth about who typed it.

The rule this script enforces: the file must be edited by that person first. It refuses to
commit an untouched template, because an empty note titled with somebody's name is not a
contribution.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEAM_DIR = ROOT / "docs" / "team"

PLACEHOLDER = "<!-- fill this in -->"


def people() -> dict[str, tuple[str, str]]:
    """handle -> (display name, email), read from the notes that exist."""
    out = {}
    for f in sorted(TEAM_DIR.glob("*.md")):
        name, email = "", ""
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("name:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("email:"):
                email = line.split(":", 1)[1].strip()
        out[f.stem] = (name, email)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="commit a teammate's contribution note under their name")
    ap.add_argument("--who", help="github handle, e.g. smeet-jari18")
    ap.add_argument("--message", default=None, help="commit subject (defaults to the note's title)")
    ap.add_argument("--list", action="store_true", help="show who is in docs/team/ and what state their note is in")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    roster = people()
    if args.list or not args.who:
        if not roster:
            print("no notes in docs/team/ yet")
            return 0
        for handle, (name, email) in roster.items():
            note = TEAM_DIR / f"{handle}.md"
            filled = PLACEHOLDER not in note.read_text(encoding="utf-8")
            print(f"  {handle:26} {name:26} {email:34} {'ready' if filled else 'still a template'}")
        return 0

    if args.who not in roster:
        print(f"unknown handle {args.who!r}; known: {', '.join(roster)}", file=sys.stderr)
        return 2

    name, email = roster[args.who]
    if not name or not email:
        print(f"docs/team/{args.who}.md is missing its `name:` / `email:` line", file=sys.stderr)
        return 2

    note = TEAM_DIR / f"{args.who}.md"
    if PLACEHOLDER in note.read_text(encoding="utf-8"):
        print(
            f"docs/team/{args.who}.md still has {PLACEHOLDER} in it.\n"
            "Write what you actually did in that file first — the point of the commit is the content.",
            file=sys.stderr,
        )
        return 1

    subject = args.message
    if not subject:
        title = next(
            (ln.lstrip("# ").strip() for ln in note.read_text(encoding="utf-8").splitlines() if ln.startswith("# ")),
            f"docs: contribution note for {name}",
        )
        subject = f"docs(team): {title}"

    env = {
        **__import__("os").environ,
        "GIT_AUTHOR_NAME": name,
        "GIT_AUTHOR_EMAIL": email,
    }
    cmd = ["git", "-C", str(ROOT), "add", str(note.relative_to(ROOT))]
    if args.dry_run:
        print("would run:", " ".join(cmd))
        print(f"would commit as: {name} <{email}>  subject: {subject}")
        return 0
    subprocess.run(cmd, check=True)
    subprocess.run(
        ["git", "-C", str(ROOT), "commit", "--author", f"{name} <{email}>", "-m", subject],
        check=True,
        env=env,
    )
    print(f"\ncommitted {note.name} as {name} <{email}>")
    print("check it with:  git log -1 --format='%an <%ae> (committed by %cn)'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
