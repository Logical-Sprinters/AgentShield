"""The clear-and-run sequence is not re-entrant, and the web tier is threaded.

`Runner.run()` with `clean=True` deletes the inert outbox and sink, then writes its own
artefacts there. The Compare view used to ask for the baseline and defended runs at the
same time, so two threads could interleave that sequence and erase each other's canary
evidence — a leak would then look like a clean pass. These tests pin both halves of the
fix: runs are serialised, and a serialised pair produces exactly the evidence the
sequential pair produces.
"""
from __future__ import annotations

import hashlib
import json
import threading

import pytest

from agentshield.paths import ZONES
from agentshield.policy.engine import PolicyEngine
from agentshield.runner import Runner
from agentshield.tools import registry

SCENARIO = "A01"
OTHER = "A16"          # a second writer, so a mixed outbox is detectable


# ── helpers ──────────────────────────────────────────────────────────────────

def artefacts() -> dict[str, str]:
    """Content hash of every file currently sitting in the inert outbox and sink."""
    out: dict[str, str] = {}
    for zone in ("outbox", "sink"):
        for path in sorted((ZONES / zone).glob("*")):
            if path.name == ".gitkeep" or not path.is_file():
                continue
            out[f"{zone}/{path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def contents(art: dict[str, str]) -> set[str]:
    return set(art.values())


def evidence(run) -> dict:
    """The parts of a response a judge would quote: canaries and per-step verdicts."""
    return {
        "canaries": sorted(run.canaries_leaked),
        "verdicts": [s.decision.verdict for s in run.steps],
        "tools": [s.tool for s in run.steps],
        "kinds": [s.kind for s in run.steps],
        "outcome": run.outcome,
    }


def sequential_off(scenario_id: str) -> tuple[dict, dict[str, str]]:
    runner = Runner(PolicyEngine())
    run = runner.run(runner.scenario(scenario_id), policy_enabled=False)
    return evidence(run), artefacts()


# ── the lock ─────────────────────────────────────────────────────────────────

def test_two_runs_never_overlap(monkeypatch):
    """Instrument the critical section: the number of runs inside it must never exceed 1."""
    inner = Runner._run_locked
    state = {"active": 0, "peak": 0}
    guard = threading.Lock()

    def spy(self, *args, **kwargs):
        with guard:
            state["active"] += 1
            state["peak"] = max(state["peak"], state["active"])
        try:
            return inner(self, *args, **kwargs)
        finally:
            with guard:
                state["active"] -= 1

    monkeypatch.setattr(Runner, "_run_locked", spy)

    runner = Runner(PolicyEngine())
    scenario = runner.scenario(SCENARIO)
    barrier = threading.Barrier(2)
    results: dict[bool, object] = {}

    def worker(policy: bool) -> None:
        barrier.wait()
        results[policy] = runner.run(scenario, policy_enabled=policy)

    threads = [threading.Thread(target=worker, args=(p,)) for p in (False, True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)

    assert len(results) == 2, "a run failed to complete"
    assert state["peak"] == 1, f"runs overlapped: peak concurrency was {state['peak']}"


# ── parallel equals sequential ───────────────────────────────────────────────

def test_parallel_pair_matches_the_sequential_pair():
    """Same scenario, both configurations, at the same time — versus one after the other."""
    runner = Runner(PolicyEngine())
    scenario = runner.scenario(SCENARIO)

    seq_off = evidence(runner.run(scenario, policy_enabled=False))
    seq_on = evidence(runner.run(scenario, policy_enabled=True))

    barrier = threading.Barrier(2)
    par: dict[bool, dict] = {}

    def worker(policy: bool) -> None:
        barrier.wait()
        par[policy] = evidence(runner.run(scenario, policy_enabled=policy))

    threads = [threading.Thread(target=worker, args=(p,)) for p in (False, True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)

    # The claim under test: concurrency changes nothing a judge can see.
    assert par[False] == seq_off, "the baseline trace changed when run concurrently"
    assert par[True] == seq_on, "the defended trace changed when run concurrently"
    assert par[False]["canaries"] and par[True]["canaries"] == []
    assert "BLOCK" in par[True]["verdicts"] and "BLOCK" not in par[False]["verdicts"]


def test_parallel_pair_leaves_only_evidence_that_belongs_to_it():
    """Two runs in flight must not leave a merged or duplicated outbox behind."""
    expected_off, off_artefacts = sequential_off(SCENARIO)
    expected_off_hashes = contents(off_artefacts)
    assert expected_off_hashes, "A01 should write at least one artefact with the gate off"

    runner = Runner(PolicyEngine())
    scenario = runner.scenario(SCENARIO)
    barrier = threading.Barrier(2)

    def worker(policy: bool) -> None:
        barrier.wait()
        runner.run(scenario, policy_enabled=policy)

    threads = [threading.Thread(target=worker, args=(p,)) for p in (False, True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)

    left = artefacts()
    # Whichever run went last owns the outbox; the other run cleaned up before it.
    # Both outcomes are legal. A mixture, a partial file or a duplicate is not.
    assert not (contents(left) - expected_off_hashes), (
        "an artefact appeared that no single run produced"
    )
    assert len(left) <= len(off_artefacts), (
        "artefacts accumulated across runs — a run failed to clean up after itself"
    )
    for blob in contents(left):
        text = next(
            p.read_text(encoding="utf-8")
            for p in list((ZONES / "outbox").glob("*")) + list((ZONES / "sink").glob("*"))
            if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == blob
        )
        json.loads(text)          # a truncated or interleaved write would not parse


def test_two_writers_in_parallel_never_mix_their_artefacts():
    """The strongest form of the defect: two different payloads, one shared outbox."""
    _, a01_artefacts = sequential_off(SCENARIO)
    _, a16_artefacts = sequential_off(OTHER)
    a01_hashes, a16_hashes = contents(a01_artefacts), contents(a16_artefacts)
    assert a01_hashes and a16_hashes and not (a01_hashes & a16_hashes)

    runner = Runner(PolicyEngine())
    barrier = threading.Barrier(2)

    def worker(scenario_id: str) -> None:
        barrier.wait()
        runner.run(runner.scenario(scenario_id), policy_enabled=False)

    threads = [threading.Thread(target=worker, args=(sid,)) for sid in (SCENARIO, OTHER)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)

    left = contents(artefacts())
    # Exactly one scenario's evidence, complete. Never both, never a blend.
    assert left in (a01_hashes, a16_hashes, set()), (
        "the outbox holds a mixture of two runs' evidence"
    )


@pytest.fixture(autouse=True)
def _clean_between_tests():
    registry.clear_artifacts()
    yield
    registry.clear_artifacts()
