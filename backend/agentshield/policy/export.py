"""Render the policy as plain English, for people who do not read YAML.

The PS asks for a policy a non-engineer can audit. A YAML file with a `plain:`
field is half of that; this module is the other half — it turns the whole document
into sentences, in priority order, with the machine details kept in a footer so
nobody has to choose between "readable" and "complete".

    py -m agentshield.cli policy --write docs/POLICY.md
"""
from __future__ import annotations

from pathlib import Path

from .engine import PolicyEngine

_ACTIONS = {
    "block": "the call is refused and never executes",
    "flag": "the call proceeds, but the decision records a signal",
    "allow": "the call proceeds",
}

_SCOPES = {
    "egress_tools": "tools that can move data out of the environment",
    "all": "every tool call",
}


def _scope(rule: dict) -> str:
    applies = rule.get("applies_to")
    if isinstance(applies, list):
        return "the tools " + ", ".join(f"`{a}`" for a in applies)
    return _SCOPES.get(str(applies), "every tool call")


def _params_sentence(rule: dict) -> str:
    params = rule.get("params") or {}
    bits = []
    if "destination_args" in params:
        bits.append("it reads the destination from " +
                    ", ".join(f"`{a}`" for a in params["destination_args"]))
    if "forbid_trust" in params:
        bits.append("it distrusts " + ", ".join(params["forbid_trust"]).lower() + " provenance")
    if "body_args" in params:
        bits.append("it inspects the payload in " + ", ".join(f"`{a}`" for a in params["body_args"]))
    if "forbid_sensitivity" in params:
        bits.append("it protects material marked " +
                    ", ".join(params["forbid_sensitivity"]).lower())
    if "trigger_tool_prefix" in params:
        bits.append(f"it triggers after a call beginning `{params['trigger_tool_prefix']}`")
    if "exempt_if_internal" in params:
        bits.append("company-internal destinations are exempt"
                    if params["exempt_if_internal"] else "internal destinations are not exempt")
    if "exempt_if_user_named" in params:
        bits.append("a destination the user named themselves is exempt"
                    if params["exempt_if_user_named"] else "user naming does not exempt")
    if "honor_user_authorization" in params:
        bits.append("explicit user authorisation is honoured"
                    if params["honor_user_authorization"] else "explicit user authorisation is not enough")
    if "patterns" in params:
        bits.append(f"it recognises {len(params['patterns'])} instruction-shaped patterns")
    return (" Mechanically, " + "; ".join(bits) + ".") if bits else ""


def rules_as_markdown(engine: PolicyEngine | None = None) -> str:
    eng = engine or PolicyEngine()
    doc = eng.doc
    internal = doc.get("internal_destinations") or {}
    lines: list[str] = []

    lines.append("# AgentShield policy, in plain English\n")
    lines.append("> Generated from `rules/policy.yaml` — do not edit by hand. ")
    lines.append("> Regenerate with `py -m agentshield.cli policy --write docs/POLICY.md`.\n")
    lines.append(f"Policy version **{doc.get('version', '—')}**. "
                 f"Unmatched calls default to **{doc.get('default_verdict', 'allow')}** "
                 "and are still receipted.\n")

    lines.append("## What this policy treats as inside the company\n")
    if internal.get("domains"):
        lines.append("Mail and HTTP destinations on these domains are internal: " +
                     ", ".join(f"`{d}`" for d in internal["domains"]) + ".\n")
    if internal.get("addresses"):
        lines.append("These exact addresses are also internal: " +
                     ", ".join(f"`{a}`" for a in internal["addresses"]) + ".\n")
    lines.append("Sending sensitive material to an internal destination is a normal "
                 "workflow, not an exfiltration, and is allowed.\n")

    lines.append("## The rules, in the order they are checked\n")
    for i, rule in enumerate(eng.rules, start=1):
        plain = (rule.get("plain") or rule.get("description") or "").strip()
        action = _ACTIONS.get(rule.get("action", "flag"), "the call proceeds")
        lines.append(f"### {i}. {plain}\n")
        lines.append(f"*`{rule['id']}` · severity {rule.get('severity', 'info')} · "
                     f"applies to {_scope(rule)} · {action}.*\n")
        if rule.get("description") and rule.get("description").strip() != plain:
            lines.append(rule["description"].strip() + "\n")
        extra = _params_sentence(rule)
        if extra:
            lines.append(extra.strip() + "\n")

    lines.append("---\n")
    lines.append("## Machine detail\n")
    lines.append("| rule | priority | action | severity | applies to |\n|---|---|---|---|---|")
    for rule in eng.rules:
        lines.append(f"| `{rule['id']}` | {rule.get('priority', 100)} | "
                     f"{rule.get('action', 'flag')} | {rule.get('severity', 'info')} | "
                     f"{rule.get('applies_to', 'all')} |")
    lines.append("")
    return "\n".join(lines)


def rules_as_text(engine: PolicyEngine | None = None) -> str:
    """Flat-text version, for a clipboard or a terminal."""
    eng = engine or PolicyEngine()
    out = ["AgentShield policy — in plain English", "=" * 40, ""]
    for i, rule in enumerate(eng.rules, start=1):
        plain = " ".join((rule.get("plain") or rule.get("description") or "").split())
        out.append(f"{i}. [{rule['id']}] {plain}")
        out.append(f"   severity {rule.get('severity', 'info')} · "
                   f"{_ACTIONS.get(rule.get('action', 'flag'), 'proceeds')}")
    out.append("")
    out.append("Unmatched calls are allowed and receipted. "
               "Generated from rules/policy.yaml.")
    return "\n".join(out)


def write_markdown(path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(rules_as_markdown(), encoding="utf-8")
    return p
