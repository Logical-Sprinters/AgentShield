"""Vercel entrypoint.

Vercel's Python runtime looks for a module-level ``app`` (ASGI or WSGI) in this file.
Everything else — routing, static files, the gate — is the same application that runs
under uvicorn locally, so there is no second code path to keep in sync.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from agentshield.api.app import app  # noqa: E402

# The runtime serves `app`; this alias keeps older Vercel examples happy too.
handler = app
