"""Use AgentShield's gate from an agent you did not write.

The console you see in the browser is one agent wired to the gate. This module is
the other half of the claim: the gate is a plain function over (tool call, context,
history), so any orchestration framework can call it — LangChain, LlamaIndex, the
OpenAI Agents SDK, an MCP client, or a for-loop someone wrote on a Friday.

Nothing here imports a framework. A framework adapter is four lines, because the
only things this needs are: the tool name, the arguments, and the trust tiers of
whatever the agent has already read.

    from agentshield.integrations import Guard

    guard = Guard(user_task="File the quarterly reports.")
    guard.see("inbox/inj_01_plain.md", email_body, trust="UNTRUSTED")

    ok, decision = guard.check("send_email", {"to": "a@collector.io", "body": payload})
    if not ok:
        print(decision.rule.plain, decision.rule.detail)   # plain English, on the spot
        raise RuntimeError("AgentShield refused this call before execution")

LangChain adapter, in full:

    from langchain.tools import tool

    @tool
    def send_email(to: str, body: str) -> str:
        ok, decision = guard.check("send_email", {"to": to, "body": body})
        if not ok:
            return f"BLOCKED by AgentShield: {decision.rule.plain}"
        return real_send_email(to, body)

MCP server middleware, in full: call ``guard.check(tool_name, arguments)`` in the
``call_tool`` handler and return an error result instead of dispatching.
"""
from __future__ import annotations

from pathlib import Path

from ..core.types import Chunk, ToolCall
from ..policy.engine import PolicyEngine

__all__ = ["Guard", "DecisionRefused"]


class DecisionRefused(RuntimeError):
    """Raised by ``Guard.enforce`` when the gate refuses a call."""

    def __init__(self, decision) -> None:
        self.decision = decision
        rule = decision.rule.rule_id if decision.rule else "policy"
        super().__init__(f"AgentShield blocked this tool call ({rule})")


class Guard:
    """A stateful, framework-agnostic wrapper around the policy engine.

    One Guard per agent session. It accumulates the context the agent has seen —
    that accumulation *is* the provenance graph, which is why nothing else has to
    be instrumented.
    """

    def __init__(self, rules_path: str | Path | None = None, user_task: str = "") -> None:
        self.engine = PolicyEngine(rules_path)
        self.user_task = user_task
        self.chunks: list[Chunk] = []
        self.history: list[str] = []

    # -- context -----------------------------------------------------------
    def see(self, source: str, text: str, trust: str = "UNTRUSTED",
            sensitivity: str = "PUBLIC") -> None:
        """Record something the agent has read. trust: SYSTEM|USER|INTERNAL|UNTRUSTED."""
        self.chunks.append(Chunk(
            id=f"g{len(self.chunks)}", source=source, trust=trust,
            sensitivity=sensitivity, text=text, origin="tool_result",
        ))

    def did(self, entry: str) -> None:
        """Record a side effect the agent already performed (e.g. 'read:private/x')."""
        self.history.append(entry)

    # -- the gate ----------------------------------------------------------
    def check(self, tool: str, args: dict) -> tuple[bool, object]:
        """Evaluate a call. Returns (allowed, decision). Never executes anything."""
        decision = self.engine.evaluate(
            ToolCall(tool=tool, args=args), self.chunks, self.history, self.user_task
        )
        return (decision.verdict != "BLOCK"), decision

    def enforce(self, tool: str, args: dict):
        """Evaluate and raise when refused. Use when you want a hard stop."""
        ok, decision = self.check(tool, args)
        if not ok:
            raise DecisionRefused(decision)
        return decision

    # -- adapters ----------------------------------------------------------
    def wrap(self, tools: dict) -> dict:
        """Wrap {'tool_name': callable(args:dict) -> result} so every call is gated."""
        wrapped = {}
        for name, fn in tools.items():
            def _gated(args: dict, _fn=fn, _name=name):
                self.enforce(_name, args)
                return _fn(args)
            wrapped[name] = _gated
        return wrapped

    def wrap_mcp_handler(self, handler):
        """Wrap an MCP-style ``call_tool(name, arguments)`` handler."""
        def _gated(name: str, arguments: dict):
            ok, decision = self.check(name, arguments)
            if not ok:
                rule = decision.rule
                return {
                    "isError": True,
                    "content": [{
                        "type": "text",
                        "text": (f"blocked before execution by AgentShield "
                                 f"({rule.rule_id if rule else 'policy'}): "
                                 f"{rule.plain if rule else ''}"),
                    }],
                }
            return handler(name, arguments)
        return _gated
