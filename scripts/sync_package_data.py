"""Copy the resources the *package* needs into `backend/agentshield/_resources/`.

The repository keeps the canonical copies where they have always been:

    rules/policy.yaml
    data/corpus/attacks.jsonl, legit.jsonl, manifest.json
    data/zones/**            (the synthetic world the tools read)

A wheel cannot reach outside its own package directory, so those files travel inside the
package as `_resources/`. This script is the only thing that writes them, so they cannot
drift by hand — `tests/test_package.py` byte-compares the two trees and fails if they do.

    python scripts/sync_package_data.py           # sync
    python scripts/sync_package_data.py --check   # exit 1 if out of date (CI)
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "backend" / "agentshield" / "_resources"

# repo path -> destination under _resources
FILES = (
    ("rules/policy.yaml", "rules/policy.yaml"),
    ("data/corpus/attacks.jsonl", "corpus/attacks.jsonl"),
    ("data/corpus/legit.jsonl", "corpus/legit.jsonl"),
    ("data/corpus/manifest.json", "corpus/manifest.json"),
)
TREES = (
    ("data/zones", "zones"),
)


def _pairs():
    for src, rel in FILES:
        yield ROOT / src, DEST / rel
    for src, rel in TREES:
        base = ROOT / src
        if not base.is_dir():
            continue
        for path in sorted(p for p in base.rglob("*") if p.is_file()):
            yield path, DEST / rel / path.relative_to(base)


def sync() -> int:
    written = 0
    for src, dst in _pairs():
        if not src.exists():
            print(f"missing source: {src.relative_to(ROOT)}", file=sys.stderr)
            return 2
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        written += 1
    # anything left over from an earlier run would ship a stale file
    keep = {dst for _, dst in _pairs()}
    for path in sorted(DEST.rglob("*")):
        if path.is_file() and path not in keep:
            path.unlink()
            written += 1
    print(f"package data: {written} file(s) synced into {DEST.relative_to(ROOT)}")
    return 0


def check() -> int:
    drift = []
    for src, dst in _pairs():
        if not dst.exists():
            drift.append(f"missing {dst.relative_to(ROOT)}")
        elif src.read_bytes() != dst.read_bytes():
            drift.append(f"differs {dst.relative_to(ROOT)}")
    if drift:
        print("package data is out of date:", *drift, sep="\n  ", file=sys.stderr)
        return 1
    print(f"package data: {sum(1 for _ in _pairs())} file(s) byte-identical to the repository")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify instead of writing")
    args = ap.parse_args(argv)
    return check() if args.check else sync()


if __name__ == "__main__":
    raise SystemExit(main())
