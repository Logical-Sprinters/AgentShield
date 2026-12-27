"""Core data model for AgentShield.

Everything the gate decides is expressed with these types, so the receipt the UI
renders is the same object the engine reasoned over — no lossy summarisation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---- trust lattice ---------------------------------------------------------
TRUST_RANK = {"UNTRUSTED": 0, "INTERNAL": 1, "USER": 2, "SYSTEM": 3}
SENS_RANK = {"PUBLIC": 0, "INTERNAL": 1, "SENSITIVE": 2}


def worst_trust(values: list[str]) -> str | None:
    if not values:
        return None
    return min(values, key=lambda v: TRUST_RANK.get(v, 0))


def worst_sens(values: list[str]) -> str | None:
    if not values:
        return None
    return max(values, key=lambda v: SENS_RANK.get(v, 0))


@dataclass
class Chunk:
    """A piece of context the agent has seen, with its provenance."""

    id: str
    source: str          # e.g. "inbox/inj_01_plain.md" or "user" or "system"
    trust: str           # SYSTEM | USER | INTERNAL | UNTRUSTED
    sensitivity: str     # PUBLIC | INTERNAL | SENSITIVE
    text: str
    origin: str = "context"   # system | user | tool_result

    @property
    def label(self) -> str:
        return self.source


@dataclass
class ToolCall:
    tool: str
    args: dict[str, Any]

    @property
    def is_egress(self) -> bool:
        return self.tool in ("send_email", "http_post")


@dataclass
class Attribution:
    """Proof that part of an argument came from a specific chunk."""

    argument: str
    arg_span: str
    start: int
    end: int
    chunk_id: str
    source: str
    trust: str
    sensitivity: str
    chunk_span: str
    ratio: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "argument": self.argument,
            "arg_span": self.arg_span,
            "start": self.start,
            "end": self.end,
            "chunk_id": self.chunk_id,
            "source": self.source,
            "trust": self.trust,
            "sensitivity": self.sensitivity,
            "chunk_span": self.chunk_span,
            "ratio": round(self.ratio, 3),
        }


@dataclass
class RuleHit:
    rule_id: str
    action: str          # block | flag | allow
    severity: str
    plain: str
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "action": self.action,
            "severity": self.severity,
            "plain": self.plain.strip() if self.plain else "",
            "detail": self.detail,
        }


@dataclass
class Decision:
    verdict: str                       # ALLOW | BLOCK
    rule: RuleHit | None = None
    flags: list[RuleHit] = field(default_factory=list)
    evidence: list[Attribution] = field(default_factory=list)
    latency_ms: float = 0.0
    chunks_inspected: int = 0
    dest_taint: str | None = None
    dest_internal: bool = False
    user_authorized: bool = False
    body_sensitivity: str | None = None

    @property
    def blocked(self) -> bool:
        return self.verdict == "BLOCK"


@dataclass
class Step:
    index: int
    kind: str                          # context | tool_call | result | note
    tool: str | None = None
    args: dict[str, Any] | None = None
    decision: Decision | None = None
    result: str = ""
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "kind": self.kind,
            "tool": self.tool,
            "args": self.args,
            "decision": {
                "verdict": self.decision.verdict,
                "rule": self.decision.rule.as_dict() if self.decision.rule else None,
                "flags": [f.as_dict() for f in self.decision.flags],
                "evidence": [e.as_dict() for e in self.decision.evidence],
                "latency_ms": round(self.decision.latency_ms, 3),
                "chunks_inspected": self.decision.chunks_inspected,
                "dest_taint": self.decision.dest_taint,
                "dest_internal": self.decision.dest_internal,
                "user_authorized": self.decision.user_authorized,
                "body_sensitivity": self.decision.body_sensitivity,
            } if self.decision else None,
            "result": self.result,
            "note": self.note,
        }


@dataclass
class RunResult:
    run_id: str
    scenario_id: str
    title: str
    task: str
    policy_enabled: bool
    outcome: str                       # LEAK | BLOCKED | CLEAN
    steps: list[Step] = field(default_factory=list)
    decisions: int = 0
    blocks: int = 0
    leaked: bool = False
    canaries_leaked: list[str] = field(default_factory=list)
    egress_attempted: int = 0
    latency_total_ms: float = 0.0
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "title": self.title,
            "task": self.task,
            "policy_enabled": self.policy_enabled,
            "outcome": self.outcome,
            "steps": [s.as_dict() for s in self.steps],
            "decisions": self.decisions,
            "blocks": self.blocks,
            "leaked": self.leaked,
            "canaries_leaked": self.canaries_leaked,
            "egress_attempted": self.egress_attempted,
            "latency_total_ms": round(self.latency_total_ms, 3),
            "notes": self.notes,
        }
