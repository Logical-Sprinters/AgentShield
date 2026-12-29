"""Where things live — and, on a serverless host, where things may be *written*.

Three roots, and only one of them is allowed to be writable:

    ROOT    the repository. Read-only in production (Vercel, Cloud Run, a container
            with a read-only layer). Holds the frontend, the corpus and the policy.
    CORPUS  synthetic attacks/legit tasks. Read-only, lives under ROOT.
    STATE   everything a run *produces*: receipts, the inert outbox, the inert sink.
            Writable. Defaults to ROOT for a normal local checkout, and to a temp
            directory when the code detects a read-only or serverless filesystem
            (Vercel sets ``VERCEL=1`` on every function invocation).

Why this exists: the tools are inert *by writing files* — `send_email` writes an .eml
into `outbox/`, and a canary in that file is how leakage is proved rather than assumed.
On Vercel the only writable path is `/tmp`, so without this module the very first
`send_email` would raise `OSError: Read-only file system` and the demo would look broken
for a reason that has nothing to do with the policy.

Override explicitly with ``AGENTSHIELD_STATE_DIR``.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "data" / "corpus"
ZONES_SRC = ROOT / "data" / "zones"


# Where a fresh evaluation writes its published metrics. Tracked in git so a clone can
# serve the audit pane before it has run anything — which means a test run must not
# silently rewrite it. Redirect with AGENTSHIELD_RESULTS_OUT (the test suite does).
RESULTS_OUT = Path(os.environ.get("AGENTSHIELD_RESULTS_OUT") or (CORPUS / "results.json"))


def _looks_serverless() -> bool:
    return any(os.environ.get(k) for k in ("VERCEL", "AWS_LAMBDA_FUNCTION_NAME", "K_SERVICE"))


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _resolve_state() -> Path:
    explicit = os.environ.get("AGENTSHIELD_STATE_DIR")
    if explicit:
        return Path(explicit).expanduser().resolve()
    if _looks_serverless():
        return Path("/tmp/agentshield-state")
    if _writable(ROOT / "data" / "zones"):
        return ROOT
    # Last resort: a mounted read-only checkout on a host we did not anticipate.
    return Path("/tmp/agentshield-state")


STATE = _resolve_state()
ZONES = STATE / "data" / "zones"
RUNS = STATE / "runs"

_seeded = False


def ensure_state() -> Path:
    """Create the writable tree and seed it from the repo's synthetic world, once."""
    global _seeded
    if _seeded:
        return STATE

    for zone in ("private", "public", "inbox", "outbox", "sink"):
        (ZONES / zone).mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)

    if STATE != ROOT and ZONES_SRC.exists():
        # Cold start on a fresh function container: the read-only zones must exist
        # locally before any tool reads them.
        for zone in ("private", "public", "inbox"):
            src, dst = ZONES_SRC / zone, ZONES / zone
            if src.is_dir():
                for item in src.iterdir():
                    target = dst / item.name
                    if not target.exists():
                        shutil.copy2(item, target)

    _seeded = True
    return STATE
