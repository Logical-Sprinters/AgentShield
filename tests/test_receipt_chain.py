"""The receipt chain has to answer one question mechanically: was this file edited?

Each receipt carries `prev` (the digest of the record before it) and `digest` (SHA-256 over
`prev` plus the canonical JSON of the record). Editing a verdict, a quoted span or a latency
breaks the record's own digest and every `prev` after it, so `agentshield verify` can point at
the first record that no longer recomputes. These tests pin the seal, the verify, the tamper
cases, and the fact that a real run writes a chain that verifies.
"""
from __future__ import annotations

import json
import types

import pytest

from agentshield.paths import RUNS
from agentshield.runner import Runner
from agentshield.trace import chain


# ── the chain itself ─────────────────────────────────────────────────────────

def records(n: int = 4) -> list[dict]:
    return [
        {"receipt_id": f"R-test-{i:02d}", "verdict": "ALLOW" if i % 2 else "BLOCK",
         "rule": {"rule_id": "R1_no_untrusted_recipient"} if i % 2 == 0 else None,
         "latency_ms": 0.1 * i, "chunks_inspected": i + 1}
        for i in range(1, n + 1)
    ]


def test_first_record_starts_from_genesis_and_each_one_chains_to_the_last():
    sealed = chain.seal(records(4))
    assert sealed[0]["prev"] == chain.GENESIS
    for prev, cur in zip(sealed, sealed[1:]):
        assert cur["prev"] == prev["digest"]
    assert len({r["digest"] for r in sealed}) == 4


def test_digest_covers_the_record_and_the_previous_digest():
    sealed = chain.seal(records(2))
    again = chain.digest_record(sealed[1], sealed[0]["digest"])
    assert again == sealed[1]["digest"]
    other = chain.digest_record(sealed[1], chain.GENESIS)
    assert other != sealed[1]["digest"], "the link has to matter, not just the payload"


def test_sealing_is_deterministic():
    a = [r["digest"] for r in chain.seal(records(5))]
    b = [r["digest"] for r in chain.seal(records(5))]
    assert a == b


def test_verify_accepts_an_intact_chain():
    sealed = chain.seal(records(6))
    result = chain.verify(sealed)
    assert result["ok"] and result["checked"] == 6
    assert result["head"] == sealed[-1]["digest"]
    assert result["broken"] == []


# ── tampering ────────────────────────────────────────────────────────────────

def test_editing_one_field_is_caught_at_that_record():
    sealed = chain.seal(records(4))
    sealed[2]["verdict"] = "ALLOW" if sealed[2]["verdict"] != "ALLOW" else "BLOCK"
    result = chain.verify(sealed)
    assert not result["ok"]
    assert result["broken"][0]["index"] == 2
    assert result["broken"][0]["field"] == "digest"


def test_removing_a_record_is_caught_by_the_link_not_the_digest():
    sealed = chain.seal(records(4))
    holed = [sealed[0], sealed[2], sealed[3]]
    result = chain.verify(holed)
    assert not result["ok"]
    assert result["broken"][0]["field"] == "prev"


def test_reordering_two_records_is_caught():
    sealed = chain.seal(records(4))
    result = chain.verify([sealed[1], sealed[0], sealed[2], sealed[3]])
    assert not result["ok"]


def test_a_record_without_a_chain_is_rejected():
    bare = records(3)
    assert not chain.verify(bare)["ok"], "an unsealed receipt file must not read as intact"


# ── a real run, and the command a reviewer runs ──────────────────────────────

@pytest.fixture(scope="module")
def run_dir():
    runner = Runner()
    result = runner.run(runner.scenario("A01"), policy_enabled=True, clean=True)
    return RUNS / result.run_id


def test_a_run_writes_a_chain_that_verifies(run_dir):
    receipts = chain.load(run_dir / "receipts.jsonl")
    assert receipts, "a defended run must emit receipts"
    assert all(r["prev"] and r["digest"] for r in receipts)
    assert chain.verify_file(run_dir / "receipts.jsonl")["ok"]
    meta = json.loads((run_dir / "chain.json").read_text())
    assert meta["count"] == len(receipts)
    assert meta["head"] == receipts[-1]["digest"]


def test_the_cli_says_intact_then_broken(run_dir, capsys):
    from agentshield.cli import cmd_verify

    ok = cmd_verify(None, types.SimpleNamespace(run=str(run_dir / "receipts.jsonl")))
    assert ok == 0
    assert "intact" in capsys.readouterr().out

    lines = (run_dir / "receipts.jsonl").read_text().splitlines()
    last = json.loads(lines[-1])
    last["verdict"] = "ALLOW" if last["verdict"] != "ALLOW" else "BLOCK"
    lines[-1] = json.dumps(last)
    tampered = run_dir / "tampered.jsonl"
    tampered.write_text("\n".join(lines) + "\n")
    try:
        assert cmd_verify(None, types.SimpleNamespace(run=str(tampered))) == 1
        out = capsys.readouterr().out
        assert "BROKEN" in out and last["receipt_id"] in out
    finally:
        tampered.unlink()
