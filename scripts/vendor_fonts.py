#!/usr/bin/env python3
"""Vendor the webfonts into frontend/fonts/ so the demo never touches a CDN.

Why this exists: the console is shown on a projector, on venue wi-fi, sometimes offline.
A `fonts.googleapis.com` <link> turns that into a silent restyle — the layout survives, the
typography does not. This script fetches the same stylesheet the browser would, downloads
only the latin + latin-ext woff2 subsets, rewrites the URLs to local paths and writes
`frontend/fonts/fonts.css`. Run it once; the output is committed.

Usage:
    python3 scripts/vendor_fonts.py            # refresh
    python3 scripts/vendor_fonts.py --check    # exit 1 if any CDN reference remains
"""

from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "fonts"

FAMILIES = (
    "Silkscreen:wght@400;700",
    "Instrument+Serif:ital@0;1",
    "Inter:wght@300;400;500;600;700",
    "JetBrains+Mono:wght@400;500",
)
CSS_URL = (
    "https://fonts.googleapis.com/css2?"
    + "&".join(f"family={f}" for f in FAMILIES)
    + "&display=swap"
)
# A modern UA is what makes Google serve woff2 instead of legacy ttf.
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)
# latin only: the interface is English, and latin already covers the punctuation it uses
# (·, —, ’, →). latin-ext is ~440 KB of glyphs no screen can reach — the sort of weight
# that is invisible in a demo and obvious in a diff.
KEEP_SUBSETS = ("latin",)

CDN_PATTERN = re.compile(r"https?://(fonts\.googleapis\.com|fonts\.gstatic\.com)")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 - fixed allowlist
        return r.read()


def slug(family: str, weight: str, style: str, subset: str) -> str:
    f = family.lower().replace(" ", "-")
    return f"{f}-{weight}{'-italic' if style == 'italic' else ''}-{subset}.woff2"


def main() -> int:
    if "--check" in sys.argv:
        hits = []
        for p in (ROOT / "frontend").rglob("*"):
            if p.suffix in {".html", ".css", ".js"}:
                for i, line in enumerate(p.read_text().splitlines(), 1):
                    if CDN_PATTERN.search(line):
                        hits.append(f"{p.relative_to(ROOT)}:{i}: {line.strip()[:80]}")
        if hits:
            print("\n".join(hits))
            print(f"\n{len(hits)} external font reference(s) — run scripts/vendor_fonts.py")
            return 1
        print("no external font references")
        return 0

    css = fetch(CSS_URL).decode()
    OUT.mkdir(parents=True, exist_ok=True)

    # Split the stylesheet into (comment-header, @font-face block) pairs.
    blocks = re.findall(r"/\*\s*([a-z-]+)\s*\*/\s*(@font-face\s*\{[^}]*\})", css)
    if not blocks:
        print("could not parse the stylesheet — aborting rather than shipping a half-vendored font set")
        return 1

    written, out_css = [], []
    for subset, block in blocks:
        if subset not in KEEP_SUBSETS:
            continue
        url = re.search(r"url\((https://[^)]+\.woff2)\)", block)
        if not url:
            continue
        family = re.search(r"font-family:\s*'([^']+)'", block).group(1)
        weight = re.search(r"font-weight:\s*(\d+)", block).group(1)
        style = re.search(r"font-style:\s*(\w+)", block).group(1)
        name = slug(family, weight, style, subset)
        data = fetch(url.group(1))
        (OUT / name).write_bytes(data)
        written.append((name, len(data)))
        out_css.append(f"/* {subset} */\n" + block.replace(url.group(1), f"/fonts/{name}"))

    (OUT / "fonts.css").write_text(
        "/* Vendored from Google Fonts — latin + latin-ext subsets only.\n"
        "   Regenerate with python3 scripts/vendor_fonts.py */\n\n" + "\n".join(out_css) + "\n"
    )
    total = sum(n for _, n in written)
    print(f"{len(written)} woff2 files · {total / 1024:.0f} KB · frontend/fonts/fonts.css")
    for name, n in written:
        print(f"  {name:52s} {n / 1024:6.1f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
