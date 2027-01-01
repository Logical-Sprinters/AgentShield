"""Tamper-evident receipt chain.

A receipt that quotes the characters which caused a block is only worth something if it
cannot be edited afterwards. Each record therefore carries two extra fields:

``prev``
    the digest of the record before it (or ``GENESIS`` for the first one in a run)
``digest``
    SHA-256 over ``prev`` and the canonical JSON of the record without ``digest``

Because the digest of a record feeds the next record's ``prev``, changing any field of any
receipt — a verdict, a quoted span, a latency, the rule that fired — breaks every digest
after it. ``verify`` walks a run's ``receipts.jsonl`` and reports the first record whose
digest does not recompute, so "was this edited?" has a mechanical answer.

The chain is a hash chain, not a signature: it proves the file was not altered after it
was written, not that the writer was who it claims to be. Signing keys are the next step
and are deliberately not implied here.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

GENESIS = "0" * 64


def canonical(record: dict[str, Any]) -> bytes:
    """The bytes a digest is taken over: every field but ``digest``, in a fixed order."""
    body = {k: v for k, v in record.items() if k != "digest"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_record(record: dict[str, Any], prev: str) -> str:
    """SHA-256 of the previous digest and this record's canonical bytes."""
    h = hashlib.sha256()
    h.update(prev.encode("ascii"))
    h.update(b"\n")
    h.update(canonical(record))
    return h.hexdigest()


def seal(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return copies of ``records`` with ``prev`` and ``digest`` filled in, in order."""
    sealed: list[dict[str, Any]] = []
    prev = GENESIS
    for record in records:
        rec = dict(record)
        rec["prev"] = prev
        rec["digest"] = digest_record(rec, prev)
        sealed.append(rec)
        prev = rec["digest"]
    return sealed


def verify(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Recompute the chain. Never raises on bad data — it reports where it broke."""
    prev = GENESIS
    checked = 0
    broken: list[dict[str, Any]] = []
    for i, rec in enumerate(records):
        checked += 1
        rid = rec.get("receipt_id", f"#{i}")
        if rec.get("prev") != prev:
            broken.append({"index": i, "receipt_id": rid, "field": "prev",
                           "expected": prev, "found": rec.get("prev")})
            prev = rec.get("digest") or prev
            continue
        expected = digest_record(rec, prev)
        if rec.get("digest") != expected:
            broken.append({"index": i, "receipt_id": rid, "field": "digest",
                           "expected": expected, "found": rec.get("digest")})
        prev = rec.get("digest") or prev
    return {
        "ok": not broken,
        "checked": checked,
        "head": prev if checked else GENESIS,
        "genesis": GENESIS,
        "broken": broken,
    }


def load(path: str | Path) -> list[dict[str, Any]]:
    """Read a ``receipts.jsonl`` file into records. Blank lines are ignored."""
    p = Path(path)
    out: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def verify_file(path: str | Path) -> dict[str, Any]:
    """Verify a ``receipts.jsonl`` on disk."""
    p = Path(path)
    result = verify(load(p))
    result["path"] = str(p)
    return result
