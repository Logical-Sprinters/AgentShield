#!/usr/bin/env python3
"""Freeze the two palettes.

The final design decision for this build is that the *colour values* of both themes are
frozen: Arcade (dark) and Paper (light) keep every hex they shipped with. Typography,
spacing, radii, borders and shadows may change; `--bg`, `--ink`, `--title`, `--danger` etc.
may not.

This script reads the two token blocks straight out of frontend/styles.css, writes them to
docs/palette.lock.json, and in `--check` mode fails if any token drifted.

    python3 scripts/palette_lock.py            # record the freeze
    python3 scripts/palette_lock.py --check    # verify nothing drifted
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "styles.css"
LOCK = ROOT / "docs" / "palette.lock.json"

THEMES = {
    "dark": r':root,\s*body\[data-theme="ledger"\]\s*\{(?P<body>[^}]*)\}',
    "light": r'body\[data-theme="broadside"\]\s*\{(?P<body>[^}]*)\}',
}
TOKEN = re.compile(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", re.I)

# Only colour leaves the freeze covers. Radii, shadows and texture are part of the
# shape system and are expected to change in this pass; a hex is not.
COLOUR_TOKENS = {
    "--bg", "--bg-2", "--surface", "--surface-2", "--surface-3",
    "--ink", "--ink-2", "--muted", "--faint",
    "--rule", "--rule-strong", "--rule-soft",
    "--title", "--title-ink", "--action", "--action-ink",
    "--accent", "--accent-action", "--accent-hi", "--accent-soft", "--accent-ink",
    "--focus", "--focus-inv", "--cta-chip", "--saffron",
    "--danger", "--danger-soft", "--good", "--good-soft",
    "--warn", "--warn-soft", "--info", "--info-soft",
    "--band", "--band-text", "--band-muted", "--band-rule", "--band-accent",
    "--code-bg", "--code-fg",
}


def read_tokens(css_text: str | None = None) -> dict[str, dict[str, str]]:
    css = css_text if css_text is not None else CSS.read_text()
    out: dict[str, dict[str, str]] = {}
    for name, pattern in THEMES.items():
        m = re.search(pattern, css)
        if not m:
            raise SystemExit(f"palette_lock: token block for the {name} theme not found")
        block = re.sub(r"/\*.*?\*/", "", m.group("body"), flags=re.S)
        out[name] = {k: " ".join(v.split())
                     for k, v in TOKEN.findall(block) if k in COLOUR_TOKENS}
    return out


def main() -> int:
    current = read_tokens()
    # --from-git REV records the freeze from a commit, so the lock is a genuine
    # before-picture rather than whatever the working tree says today.
    if "--from-git" in sys.argv:
        rev = sys.argv[sys.argv.index("--from-git") + 1]
        css = subprocess.run(["git", "show", f"{rev}:frontend/styles.css"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        frozen = read_tokens(css)
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        LOCK.write_text(json.dumps(frozen, indent=2, sort_keys=True) + "\n")
        n = sum(len(v) for v in frozen.values())
        print(f"palette_lock: recorded {n} colour tokens from {rev} -> {LOCK.relative_to(ROOT)}")
        return 0
    if "--check" in sys.argv:
        if not LOCK.exists():
            print(f"palette_lock: no lock file at {LOCK.relative_to(ROOT)} — run without --check")
            return 1
        frozen = json.loads(LOCK.read_text())
        bad = 0
        for theme, tokens in frozen.items():
            for key, want in tokens.items():
                got = current.get(theme, {}).get(key)
                if got != want:
                    print(f"  DRIFT  {theme:5} {key:16} {want!r} -> {got!r}")
                    bad += 1
        added = {t: sorted(set(current.get(t, {})) - set(frozen.get(t, {}))) for t in frozen}
        for theme, extra in added.items():
            if extra:
                print(f"  note   {theme}: new tokens {', '.join(extra)} (allowed)")
        total = sum(len(v) for v in frozen.values())
        if bad:
            print(f"palette_lock: {bad} colour token(s) changed — the palette is frozen")
            return 1
        print(f"palette_lock: {total}/{total} colour tokens unchanged in both themes")
        return 0

    LOCK.parent.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n")
    n = sum(len(v) for v in current.values())
    print(f"palette_lock: recorded {n} tokens -> {LOCK.relative_to(ROOT)}")
    for theme, tokens in current.items():
        print(f"  {theme:5} {len(tokens)} tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
