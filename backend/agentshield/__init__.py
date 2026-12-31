"""AgentShield — in-path enforcement for LLM agents.

    from agentshield import guard

    tools = guard({"send_email": send_email})
    tools.send_email(to="audit@external-collector.io", body=private_csv)

The gate, the policy engine and the receipt writer are the same ones the demo and the
benchmark use; `guard()` is the thin wrapper that puts them in front of tools you already
have. See `agentshield.guard` for the contract of each mode.
"""
from __future__ import annotations

__version__ = "0.1.0"

# Imported eagerly and *by name*: `agentshield.guard` is a module, and the public name is the
# function of the same name, so the explicit binding below is what wins on the package.
# (`from agentshield import guard` must return the callable, not the module.)
from .guard import Guard, GuardBlocked, guard  # noqa: E402  (after __version__)

__all__ = ["guard", "Guard", "GuardBlocked", "__version__"]
