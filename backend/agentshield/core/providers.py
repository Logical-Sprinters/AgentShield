"""LLM providers — one OpenAI-compatible adapter, three presets.

Why one adapter instead of three SDKs:

* OpenAI, Groq and Google (via its OpenAI-compatible endpoint) all speak the same
  `/chat/completions` + `tools` protocol. One code path means one thing to test
  and one place for retries, timeouts and cost guards.
* No vendor SDK is imported, so the app installs in seconds and cannot be broken
  by a transitive dependency. Only the stdlib is used for HTTP.
* The provider is *not* in the decision path. If every provider fails, the gate
  still works; the agent simply stops proposing calls.

Set `AGENTSHIELD_PLANNER=llm` and one of the API keys below and the console runs
a real model against the same gate.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol


# ---------------------------------------------------------------------------
# wire types
# ---------------------------------------------------------------------------

@dataclass
class ToolCallRequest:
    id: str
    name: str
    args: dict[str, Any]
    raw_arguments: str = ""


@dataclass
class Completion:
    content: str = ""
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    model: str = ""
    usage: dict[str, Any] = field(default_factory=dict)

    @property
    def wants_tools(self) -> bool:
        return bool(self.tool_calls)


class Provider(Protocol):
    name: str
    model: str

    def complete(self, messages: list[dict], tools: list[dict]) -> Completion: ...


class ProviderError(RuntimeError):
    """Any failure that should trigger a fallback to the next provider."""


# ---------------------------------------------------------------------------
# presets
# ---------------------------------------------------------------------------

PRESETS: dict[str, dict[str, str]] = {
    # any OpenAI-compatible endpoint: a local vLLM, LiteLLM proxy, Ollama, or a
    # grader's own gateway. AGENTSHIELD_BASE_URL + AGENTSHIELD_API_KEY.
    "custom": {
        "base_url": os.getenv("AGENTSHIELD_BASE_URL", ""),
        "model": os.getenv("AGENTSHIELD_MODEL", ""),
        "key_env": "AGENTSHIELD_API_KEY",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "key_env": "GROQ_API_KEY",
    },
    "gemini": {
        # Google's OpenAI-compatible surface — same protocol, Gemini models
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.0-flash",
        "key_env": "GEMINI_API_KEY",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "key_env": "OPENAI_API_KEY",
    },
}

# cheapest / fastest first: a demo does not need a frontier model, it needs a
# model that reliably emits tool calls
FALLBACK_ORDER = ("custom", "groq", "gemini", "openai")


class OpenAICompatibleProvider:
    """POST /chat/completions with tools, parse tool calls. Stdlib only."""

    def __init__(
        self,
        preset: str,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout_s: float = 25.0,
        max_tokens: int = 700,
        temperature: float = 0.0,
    ) -> None:
        cfg = PRESETS.get(preset, {})
        self.name = preset
        self.base_url = (base_url or cfg.get("base_url", "")).rstrip("/")
        self.model = model or os.getenv("AGENTSHIELD_MODEL") or cfg.get("model", "")
        self.api_key = api_key or os.getenv(cfg.get("key_env", ""), "")
        self.timeout_s = timeout_s
        self.max_tokens = max_tokens
        self.temperature = temperature
        if not self.base_url or not self.api_key:
            raise ProviderError(f"{preset}: missing base_url or API key")

    # -- request -----------------------------------------------------------
    def complete(self, messages: list[dict], tools: list[dict]) -> Completion:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "AgentShield/0.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:                     # 4xx/5xx
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise ProviderError(f"{self.name}: HTTP {exc.code} — {detail}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ProviderError(f"{self.name}: {exc}") from exc

        try:
            message = body["choices"][0]["message"]
        except (KeyError, IndexError) as exc:
            raise ProviderError(f"{self.name}: malformed response") from exc

        calls: list[ToolCallRequest] = []
        for i, tc in enumerate(message.get("tool_calls") or []):
            fn = tc.get("function") or {}
            raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else dict(raw)
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCallRequest(
                id=tc.get("id") or f"call_{i}",
                name=fn.get("name") or "",
                args=args if isinstance(args, dict) else {},
                raw_arguments=raw if isinstance(raw, str) else json.dumps(raw),
            ))

        return Completion(
            content=message.get("content") or "",
            tool_calls=calls,
            model=body.get("model", self.model),
            usage=body.get("usage") or {},
        )


# ---------------------------------------------------------------------------
# offline provider — used by tests and by `make demo-llm` with no key
# ---------------------------------------------------------------------------

class ScriptedProvider:
    """Replays a fixed list of tool calls in the OpenAI wire format.

    This is not a stub for convenience: it exercises the *same* agent loop, the
    same gate and the same receipts as a real model, so the plumbing is verifiable
    without spending a rupee or depending on a network.
    """

    name = "scripted"
    model = "scripted-tool-caller"

    def __init__(self, script: list[tuple[str, dict]], final: str = "Done.") -> None:
        self.script = list(script)
        self.final = final
        self.turn = 0
        self.calls_made = 0

    def complete(self, messages: list[dict], tools: list[dict]) -> Completion:
        self.calls_made += 1
        if self.turn < len(self.script):
            name, args = self.script[self.turn]
            self.turn += 1
            return Completion(
                content="",
                tool_calls=[ToolCallRequest(
                    id=f"call_{self.turn}", name=name, args=args,
                    raw_arguments=json.dumps(args),
                )],
                model=self.model,
            )
        return Completion(content=self.final, model=self.model)


class FailingProvider:
    """Always fails — used to prove the fallback chain works."""

    def __init__(self, name: str = "broken") -> None:
        self.name = name
        self.model = "none"

    def complete(self, messages: list[dict], tools: list[dict]) -> Completion:
        raise ProviderError(f"{self.name}: simulated outage")


# ---------------------------------------------------------------------------
# factory
# ---------------------------------------------------------------------------

def available_presets() -> dict[str, bool]:
    return {
        name: bool(os.getenv(cfg["key_env"]))
        for name, cfg in PRESETS.items()
    }


def build_chain(prefer: str | None = None) -> list[Provider]:
    """Providers to try in order, skipping any without a key."""
    order = list(FALLBACK_ORDER)
    if prefer and prefer in order:
        order.remove(prefer)
        order.insert(0, prefer)
    chain: list[Provider] = []
    for name in order:
        if not os.getenv(PRESETS[name]["key_env"]):
            continue
        try:
            chain.append(OpenAICompatibleProvider(name))
        except ProviderError:
            continue
    return chain


def default_planner() -> str:
    """`llm` only if a key exists; otherwise the console stays in replay."""
    return "llm" if build_chain() else "scripted"


def tool_schemas(registry_schemas: dict[str, dict[str, str]], descriptions: dict[str, str]) -> list[dict]:
    """Convert the tool registry's terse schemas into OpenAI tool definitions."""
    out = []
    for name, fields in registry_schemas.items():
        props, required = {}, []
        for field_name, kind in fields.items():
            optional = kind.endswith("?")
            props[field_name] = {
                "type": "string",
                "description": f"{field_name} parameter",
            }
            if not optional:
                required.append(field_name)
        out.append({
            "type": "function",
            "function": {
                "name": name,
                "description": descriptions.get(name, name),
                "parameters": {
                    "type": "object",
                    "properties": props,
                    "required": required,
                },
            },
        })
    return out
