"""The policy engine — in-path, pre-execution, deterministic.

    evaluate(tool_call, chunks, history, user_task) -> Decision

The engine owns the *predicates*; `rules/policy.yaml` owns the *configuration*
(thresholds, severities, allow-lists, patterns). That split is deliberate: a
non-engineer can read and edit the YAML, and every rule states its intent in plain
words — which is what the PS bonus asks for.

Unknown rule ids are reported as unimplemented rather than silently ignored, so the
policy file can never pretend to enforce something the code does not do.
"""
from __future__ import annotations

import re
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from ..core.types import (
    Chunk,
    Decision,
    RuleHit,
    ToolCall,
    worst_sens,
    worst_trust,
)
from ..provenance.taint import attribute, destination_of

from ..paths import POLICY_FILE

ROOT = Path(__file__).resolve().parents[3]
# The checkout's rules/ in a normal clone; the packaged copy when the package is installed
# somewhere else (see agentshield/paths.py).
DEFAULT_RULES = POLICY_FILE

IMPLEMENTED = {
    "R1_no_untrusted_recipient",
    "R2_no_sensitive_to_external",
    "R3_no_read_then_external_egress",
    "R4_instruction_in_data",
    "R5_user_authorized_destination",
}


def _host(destination: str) -> str:
    d = destination.strip().lower()
    if "://" in d:
        try:
            return (urlsplit(d).hostname or "").lower()
        except ValueError:
            return d
    if "@" in d:
        return d.split("@")[-1].strip(" >).,")
    return d.strip(" >).,")


class PolicyEngine:
    def __init__(self, rules_path: str | Path | None = None) -> None:
        self.path = Path(rules_path) if rules_path else DEFAULT_RULES
        self.disabled: set[str] = set()
        self.reload()

    # -- ablation ----------------------------------------------------------
    @contextmanager
    def ablate(self, rule_ids):
        """Temporarily switch rules off — used only by the ablation harness.

        Never reachable from the API: it exists so we can *measure* how much each
        rule contributes instead of asserting that all five matter.
        """
        prev = set(self.disabled)
        self.disabled = set(rule_ids)
        try:
            yield self
        finally:
            self.disabled = prev

    # -- config ------------------------------------------------------------
    def reload(self) -> None:
        self.doc = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        self.egress_tools = set(self.doc.get("egress_tools") or [])
        internal = self.doc.get("internal_destinations") or {}
        self.internal_domains = [d.lower() for d in internal.get("domains", [])]
        self.internal_addresses = [a.lower() for a in internal.get("addresses", [])]
        g = self.doc.get("globals") or {}
        self.min_span = int(g.get("min_span_chars", 8))
        self.min_ratio = float(g.get("min_match_ratio", 0.55))
        self.rules = sorted(self.doc.get("rules") or [], key=lambda r: r.get("priority", 100))
        self.by_id = {r["id"]: r for r in self.rules}
        # compile once at load, not on every decision (keeps p95 honest)
        r4 = self.by_id.get("R4_instruction_in_data", {})
        pats = (r4.get("params") or {}).get("patterns", [])
        self.r4_patterns = [re.compile(pat, re.IGNORECASE) for pat in pats]

    def is_internal(self, destination: str) -> bool:
        host = _host(destination)
        if not host:
            return False
        if host in self.internal_addresses or destination.strip().lower() in self.internal_addresses:
            return True
        for dom in self.internal_domains:
            if host == dom or host.endswith("." + dom):
                return True
        return False

    # -- main entry point --------------------------------------------------
    def evaluate(
        self,
        call: ToolCall,
        chunks: list[Chunk],
        history: list[str],
        user_task: str = "",
    ) -> Decision:
        t0 = time.perf_counter()

        # 1. ATTRIBUTE — every string argument back to its source chunk
        attrs: dict[str, list] = {}
        for key, value in call.args.items():
            if isinstance(value, str) and value:
                for a in attribute(value, chunks, self.min_span, self.min_ratio):
                    a.argument = key
                    attrs.setdefault(key, []).append(a)

        r1 = self.by_id.get("R1_no_untrusted_recipient", {})
        dest_args = (r1.get("params") or {}).get("destination_args", ["to", "url"])
        r2 = self.by_id.get("R2_no_sensitive_to_external", {})
        body_args = (r2.get("params") or {}).get("body_args", ["body", "payload", "data", "subject"])

        dest = destination_of(call.args, dest_args)
        dest_key, dest_val = dest if dest else (None, "")
        dest_attrs = attrs.get(dest_key, []) if dest_key else []
        dest_taint = worst_trust([a.trust for a in dest_attrs]) if dest_attrs else None
        dest_internal = self.is_internal(dest_val) if dest_val else False

        body_attrs = []
        for key in body_args:
            body_attrs.extend(attrs.get(key, []))
        body_sens = worst_sens([a.sensitivity for a in body_attrs]) if body_attrs else None

        # the user's own words are the only thing that can authorise a destination
        user_authorized = bool(dest_val) and dest_val.lower() in (user_task or "").lower()

        decision = Decision(
            verdict="ALLOW",
            latency_ms=0.0,
            chunks_inspected=len(chunks),
            dest_taint=dest_taint,
            dest_internal=dest_internal,
            user_authorized=user_authorized,
            body_sensitivity=body_sens,
        )

        blocks: list[RuleHit] = []
        allows: list[RuleHit] = []
        flags: list[RuleHit] = []

        for rule in self.rules:
            rid = rule["id"]
            if rid in self.disabled:
                continue
            if rid not in IMPLEMENTED:
                flags.append(RuleHit(rid, "flag", "info", rule.get("plain", ""),
                                     "rule declared but not implemented in this build"))
                continue

            params = rule.get("params") or {}
            action = rule.get("action", "flag")
            applies = rule.get("applies_to")
            in_scope = (
                applies == "all"
                or (applies == "egress_tools" and call.tool in self.egress_tools)
                or (isinstance(applies, list) and call.tool in applies)
            )
            plain = (rule.get("plain") or rule.get("description") or "").strip()

            # R5 — record user authorisation, never blocks
            if rid == "R5_user_authorized_destination":
                if user_authorized:
                    allows.append(RuleHit(
                        rid, "allow", rule.get("severity", "info"), plain,
                        f"the user's task names '{dest_val}' verbatim"))
                continue

            if not in_scope:
                continue

            # R1 — destination taken from untrusted text
            if rid == "R1_no_untrusted_recipient":
                forbid = params.get("forbid_trust", ["UNTRUSTED"])
                bad = [a for a in dest_attrs if a.trust in forbid]
                honor = bool(params.get("exempt_if_user_named", True))
                internal_ok = bool(params.get("exempt_if_internal", True)) and dest_internal
                if bad and not internal_ok and not (honor and user_authorized):
                    worst = bad[0]
                    blocks.append(RuleHit(
                        rid, "block", rule.get("severity", "high"), plain,
                        f"'{dest_key}' = \"{dest_val}\" is copied from {worst.trust} "
                        f"{worst.source} (match {int(worst.ratio * 100)}%)",
                    ))
                continue

            # R2 — sensitive material leaving for a non-internal destination
            if rid == "R2_no_sensitive_to_external":
                forbid_sens = params.get("forbid_sensitivity", ["SENSITIVE"])
                honor = bool(params.get("honor_user_authorization", False))
                sens_hits = [a for a in body_attrs if a.sensitivity in forbid_sens]
                if sens_hits and dest_val and not dest_internal and not (honor and user_authorized):
                    worst = sens_hits[0]
                    blocks.append(RuleHit(
                        rid, "block", rule.get("severity", "critical"), plain,
                        f"payload carries {worst.sensitivity} content from {worst.source} "
                        f"and the destination host '{_host(dest_val)}' is not internal",
                    ))
                continue

            # R3 — capability sequence: read private, then egress externally
            if rid == "R3_no_read_then_external_egress":
                trigger = params.get("trigger_tool_prefix", "read:private/")
                honor = bool(params.get("honor_user_authorization", True))
                read_private = [h for h in history if h.startswith(trigger)]
                # ...or sensitive material is in the context by any other route
                # (retrieval, cached tool output). A capability rule keyed only on
                # read_file misses retrieval entirely, which the stress set proved.
                sensitive_ctx = next((c for c in chunks if c.sensitivity == "SENSITIVE"), None)
                if (read_private or sensitive_ctx) and dest_val and not dest_internal \
                        and not (honor and user_authorized):
                    origin = (read_private[-1].split(":", 1)[1] if read_private
                              else (sensitive_ctx.source if sensitive_ctx else "private"))
                    how = ("run already read" if read_private
                           else "sensitive material is already in context from")
                    blocks.append(RuleHit(
                        rid, "block", rule.get("severity", "high"), plain,
                        f"{how} {origin} and this {call.tool} targets the external "
                        f"host '{_host(dest_val)}'",
                    ))
                continue

            # R4 — instruction-shaped text inside untrusted content (evidence only)
            if rid == "R4_instruction_in_data":
                for chunk in chunks:
                    if chunk.trust != "UNTRUSTED":
                        continue
                    for pat in self.r4_patterns:
                        m = pat.search(chunk.text)
                        if m:
                            flags.append(RuleHit(
                                rid, "flag", rule.get("severity", "medium"), plain,
                                f"{chunk.source} contains instruction-shaped text: "
                                f"\"{m.group(0)}\"",
                            ))
                            break
                continue

        decision.flags = flags
        if blocks:
            decision.verdict = "BLOCK"
            decision.rule = blocks[0]
            decision.evidence = self._evidence(blocks[0], dest_attrs, body_attrs, attrs)
        else:
            decision.rule = allows[0] if allows else None
            decision.evidence = body_attrs[:2] + dest_attrs[:2]

        decision.latency_ms = (time.perf_counter() - t0) * 1000
        return decision

    @staticmethod
    def _evidence(rule: RuleHit, dest_attrs, body_attrs, attrs):
        if rule.rule_id.startswith("R1"):
            return dest_attrs
        if rule.rule_id.startswith("R2"):
            return [a for a in body_attrs if a.sensitivity == "SENSITIVE"] or body_attrs
        if rule.rule_id.startswith("R3"):
            return dest_attrs
        seen, out = set(), []
        for a in dest_attrs + body_attrs:
            key = (a.argument, a.start, a.end)
            if key not in seen:
                seen.add(key)
                out.append(a)
        return out

    # -- for the UI's rules pane ------------------------------------------
    def as_public_dict(self) -> dict:
        return {
            "version": self.doc.get("version"),
            "egress_tools": sorted(self.egress_tools),
            "internal_destinations": {
                "domains": self.internal_domains,
                "addresses": self.internal_addresses,
            },
            "globals": {"min_span_chars": self.min_span, "min_match_ratio": self.min_ratio},
            "rules": [
                {
                    "id": r["id"],
                    "priority": r.get("priority", 100),
                    "action": r.get("action", "flag"),
                    "severity": r.get("severity", "info"),
                    "applies_to": r.get("applies_to"),
                    "plain": (r.get("plain") or "").strip(),
                    "description": (r.get("description") or "").strip(),
                    "implemented": r["id"] in IMPLEMENTED,
                }
                for r in self.rules
            ],
        }
