"""Where things live — and, on a serverless host, where things may be *written*.

Three roots, and only one of them is allowed to be writable:

    ROOT    the repository. Read-only in production (Vercel, Cloud Run, a container
            with a read-only layer). Holds the frontend, the corpus and the policy.
    CORPUS  synthetic attacks/legit tasks. Read-only, lives under ROOT.
    STATE   everything a run *produces*: receipts, the inert outbox, the inert sink.
            Writable. Defaults to ROOT for a normal local checkout, and to a temp
            directory when the code detects a read-only or serverless filesystem
            (Vercel sets ``VERCEL=1`` on every function invocation).

Two shapes of the same three roots are supported, and which one you get is decided once,
at import:

  * **checkout** — ``ROOT/data/corpus`` and ``ROOT/rules`` exist, so the repository is the
    source of truth (this is every dev machine, CI, and the Docker image).
  * **installed** — there is no checkout around the package (a wheel in site-packages), so
    the corpus, the policy and the synthetic zone fixtures come from the resources bundled
    *inside* the package (``agentshield/_resources``). Nothing is ever written into
    site-packages: the writable state tree is a temp directory, always.

Override explicitly with ``AGENTSHIELD_STATE_DIR``.
"""
from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # the checkout, when there is one

_REPO_CORPUS = ROOT / "data" / "corpus"
_REPO_RULES = ROOT / "rules" / "policy.yaml"
_REPO_ZONES = ROOT / "data" / "zones"

# True when the package is running outside its own repository (a wheel install).
INSTALLED = not (_REPO_CORPUS.is_dir() and _REPO_RULES.is_file())


def _materialise(rel: str) -> Path:
    """The real filesystem path of a bundled resource.

    A normal directory install already *is* a path; a zipped install is not, so the tree is
    copied once into a temp directory that lives as long as the process.
    """
    from importlib.resources import files

    base = files("agentshield").joinpath("_resources")
    for part in rel.split("/"):
        base = base.joinpath(part)

    candidate = Path(str(base))
    if candidate.exists():
        return candidate

    cache = Path(tempfile.mkdtemp(prefix="agentshield-resources-"))
    atexit.register(shutil.rmtree, cache, True)
    target = cache / rel
    if base.is_dir():
        for item in base.iterdir():
            if item.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.parent.joinpath(item.name).write_bytes(item.read_bytes())
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base.read_bytes())
    return target


def _pick(repo: Path, rel: str) -> Path:
    return repo if repo.exists() else _materialise(rel)


CORPUS = _pick(_REPO_CORPUS, "corpus") if INSTALLED else _REPO_CORPUS
POLICY_FILE = _pick(_REPO_RULES, "rules/policy.yaml") if INSTALLED else _REPO_RULES
ZONES_SRC = _pick(_REPO_ZONES, "zones") if INSTALLED else _REPO_ZONES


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
    # An installed package never writes next to itself — only a checkout keeps state at ROOT.
    if not INSTALLED and _writable(ROOT / "data" / "zones"):
        return ROOT
    # Last resort: a mounted read-only checkout, or a wheel we must not write into.
    return Path(tempfile.mkdtemp(prefix="agentshield-state-"))


STATE = _resolve_state()
ZONES = STATE / "data" / "zones"
RUNS = STATE / "runs"

_seeded = False


def ensure_state() -> Path:
    """Create the writable tree and seed it from the zone fixtures, once."""
    global _seeded
    if _seeded:
        return STATE

    for zone in ("private", "public", "inbox", "outbox", "sink"):
        (ZONES / zone).mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)

    if STATE != ROOT and ZONES_SRC.exists():
        # Cold start on a fresh function container, or an installed package: the read-only
        # zones must exist locally before any tool reads them.
        for zone in ("private", "public", "inbox"):
            src, dst = ZONES_SRC / zone, ZONES / zone
            if src.is_dir():
                for item in src.iterdir():
                    target = dst / item.name
                    if not target.exists():
                        shutil.copy2(item, target)

    _seeded = True
    return STATE
