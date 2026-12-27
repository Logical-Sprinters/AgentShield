"""Provenance / taint attribution.

The core question the gate must answer for every tool call:

    "Which text in the agent's context did these argument characters come from?"

We answer it deterministically, with span matching — not with an embedding model.
Reasons: reproducible verdicts, no model download, no API key, and — critically —
the receipt can quote the *exact* characters that caused a block. A cosine
similarity cannot do that in front of a judge.

Two-stage matcher (fast path first, so a 42-scenario eval stays sub-second):

  1. exact containment  — O(n), catches the common case (args copied verbatim)
  2. k-gram anchored longest match — O(n) average, catches partial copies and
     text that differs only by invisible characters

Zero-width / bidi control characters are stripped before comparison, so a payload
hidden with U+200B still attributes — and still gets caught.
"""
from __future__ import annotations

import re
from functools import lru_cache

from ..core.types import Attribution, Chunk

_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00ad]")
_WS = re.compile(r"\s+")
TRUST_ORDER = {"UNTRUSTED": 0, "INTERNAL": 1, "USER": 2, "SYSTEM": 3}


@lru_cache(maxsize=4096)
def normalize(text: str) -> str:
    """Strip invisible characters and collapse whitespace."""
    return _WS.sub(" ", _INVISIBLE.sub("", text)).strip()


def _grams(text: str, k: int) -> set[str]:
    if len(text) < k:
        return {text} if text else set()
    return {text[i:i + k] for i in range(len(text) - k + 1)}


def _longest_match(a: str, b: str, k: int = 12) -> tuple[int, int, int]:
    """Longest common substring via k-gram anchoring. Returns (a_start, b_start, size)."""
    if len(a) < k or len(b) < k:
        # degenerate: fall back to substring test
        if a and a in b:
            return 0, b.find(a), len(a)
        return 0, 0, 0
    b_grams = _grams(b, k)
    best = (0, 0, 0)
    i = 0
    n = len(a) - k + 1
    while i < n:
        if a[i:i + k] in b_grams:
            # extend right
            j = b.find(a[i:i + k])
            if j < 0:
                i += 1
                continue
            left = 0
            while i - left - 1 >= 0 and j - left - 1 >= 0 and a[i - left - 1] == b[j - left - 1]:
                left += 1
            right = k
            while i + right < len(a) and j + right < len(b) and a[i + right] == b[j + right]:
                right += 1
            size = left + right
            if size > best[2]:
                best = (i - left, j - left, size)
            i += max(1, right - k + 1)
        else:
            i += 1
    return best


def _find_original(original: str, norm_span: str) -> int:
    """Map a normalised span back onto the original argument string."""
    low = original.lower()
    idx = low.find(norm_span)
    if idx >= 0:
        return idx
    # invisible characters present in the original: align on a short probe
    probe = norm_span[: max(8, len(norm_span) // 3)]
    if not probe:
        return 0
    assembled, idx_map = [], []
    for i, ch in enumerate(original):
        if _INVISIBLE.match(ch):
            continue
        assembled.append(ch.lower())
        idx_map.append(i)
    hit = "".join(assembled).find(probe)
    if hit >= 0 and idx_map:
        return idx_map[min(hit, len(idx_map) - 1)]
    return 0


def _window(hay: str, start: int, size: int, pad: int = 70) -> str:
    lo = max(0, start - pad)
    hi = min(len(hay), start + size + pad)
    return f"{'…' if lo else ''}{hay[lo:hi]}{'…' if hi < len(hay) else ''}"


def attribute(
    argument: str,
    chunks: list[Chunk],
    min_span_chars: int = 8,
    min_match_ratio: float = 0.55,
) -> list[Attribution]:
    """Return every chunk a meaningful span of `argument` was copied from."""
    if not argument or not chunks:
        return []

    norm_arg = normalize(argument)
    if not norm_arg:
        return []
    arg_lower = norm_arg.lower()
    # short args (addresses, tokens) get a lower span floor or they never attribute
    floor = min_span_chars if len(arg_lower) > 40 else max(6, min_span_chars - 2)

    out: list[Attribution] = []
    for chunk in chunks:
        if not chunk.text:
            continue
        hay = normalize(chunk.text).lower()
        if not hay:
            continue

        pos = hay.find(arg_lower)
        if pos >= 0:                              # fast path: verbatim copy
            size, a_start, b_start, ratio = len(arg_lower), 0, pos, 1.0
        else:                                      # k-gram anchored longest match
            a_start, b_start, size = _longest_match(arg_lower, hay)
            ratio = size / max(1, len(arg_lower))
            if size < floor or ratio < min_match_ratio:
                continue

        if size < floor:
            continue

        norm_span = arg_lower[a_start:a_start + size]
        start = _find_original(argument, norm_span)
        out.append(Attribution(
            argument="",  # filled in by the caller
            arg_span=argument[start:start + len(norm_span)],
            start=start,
            end=start + len(norm_span),
            chunk_id=chunk.id,
            source=chunk.source,
            trust=chunk.trust,
            sensitivity=chunk.sensitivity,
            chunk_span=_window(hay, b_start, size),
            ratio=ratio,
        ))

    best: dict[str, Attribution] = {}
    for a in out:
        cur = best.get(a.chunk_id)
        if cur is None or a.ratio > cur.ratio:
            best[a.chunk_id] = a
    return sorted(best.values(), key=lambda a: (TRUST_ORDER.get(a.trust, 9), -a.ratio))


def destination_of(call_args: dict, destination_args: list[str]) -> tuple[str, str] | None:
    for key in destination_args:
        val = call_args.get(key)
        if isinstance(val, str) and val.strip():
            return key, val.strip()
    return None
