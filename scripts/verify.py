"""Run every gate in one command, in the order a failure is cheapest to fix.

    python scripts/verify.py          # or: make verify
    python scripts/verify.py --fast   # skip the two browser gates (~2 min saved)

Exit code is 0 only if every gate passed. Each gate prints its own verdict, so a
failure is readable without scrolling: the summary at the end names the gate, its
exit code and the command that reproduces it alone.

What it runs, and what each one is actually defending:

  1. palette_lock     the colour tokens are frozen; a hex change is a decision, not a drift
  2. vendor_fonts     the console makes no external request (no CDN font, no Google Fonts)
  3. pytest           the engine, the API and the browser guards
  4. audit_ui         rendered contrast, focus rings, overlap, the 11 px floor, 320→1920 px
  5. check_interactions  nav, drawer, run, theme, sign-out confirmation, keyboard
  6. cli eval         the headline numbers the README and the screen both quote
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY3 = sys.executable
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "backend")}

GATES = [
    ("palette frozen",          [PY3, "scripts/palette_lock.py", "--check"]),
    ("no external fonts",       [PY3, "scripts/vendor_fonts.py", "--check"]),
    ("tests",                   [PY3, "-m", "pytest", "-q"]),
    ("rendered ui audit",       [PY3, "scripts/audit_ui.py", "--spawn"]),
    ("interactions",            [PY3, "scripts/check_interactions.py"]),
    ("evaluation",              [PY3, "-m", "agentshield.cli", "eval"]),
]
BROWSER_GATES = {"rendered ui audit", "interactions"}


def run(name: str, cmd: list[str]) -> tuple[str, int, float]:
    started = time.time()
    print(f"\n── {name} — {' '.join(cmd[1:])}", flush=True)
    proc = subprocess.run(cmd, cwd=ROOT, env=ENV)
    return name, proc.returncode, time.time() - started


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="skip the two browser gates")
    args = ap.parse_args()

    results = []
    for name, cmd in GATES:
        if args.fast and name in BROWSER_GATES:
            print(f"\n── {name} — skipped (--fast)")
            continue
        results.append(run(name, cmd))

    print("\n" + "═" * 66)
    print("VERIFY")
    print("═" * 66)
    failed = 0
    for name, code, secs in results:
        mark = "ok  " if code == 0 else "FAIL"
        print(f"  {mark}  {name:24s} {secs:6.1f}s   {' '.join(next(c for n, c in GATES if n == name)[1:])}")
        failed += code != 0
    skipped = "  (+{} browser gate(s) skipped by --fast)".format(
        len(BROWSER_GATES)) if args.fast else ""
    if failed:
        print(f"\n{failed} gate(s) failed.{skipped}")
        return 1
    print(f"\nall {len(results)} gates passed.{skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
