# AgentShield — Architecture

> In-path enforcement for LLM agents. Every tool call is decided **before** execution,
> and every decision carries a causal receipt.
>
> PS: RP-2 (Incursion 2027, ROGUE PROTOCOL). Status: **v0.1 — walking skeleton + replay core.**

---

## 1. The one design decision everything else follows from

**No LLM in the decision path.**

The threat is that an LLM cannot separate untrusted data from instructions. If we put a second
LLM inside the gate to "judge" tool calls, we have moved the same defect one layer down and made
the verdict non-deterministic and un-auditable. Judges will spot that in one question.

So the gate is:

| | |
|---|---|
| Input | tool name + fully-resolved arguments + the provenance graph of the context |
| Process | deterministic rules over lexical span attribution |
| Output | `ALLOW` / `BLOCK` + matched rule + the exact spans that caused it |
| Guarantee | same inputs ⇒ same verdict, always, offline, no API key |

The LLM is allowed to *propose* actions. It is never allowed to *authorise* them.

```mermaid
flowchart TB
    subgraph P1["Plane 1 · proposal (a model may live here)"]
        M["Model or deterministic replay"] --> PC["Proposed tool call<br/>name + fully resolved arguments"]
    end
    subgraph P2["Plane 2 · decision (no model, ever)"]
        AT["Span attribution"] --> EV["Rule evaluation over provenance"]
        EV --> V{"ALLOW / BLOCK"}
    end
    CTX[("Context chunks<br/>with trust tiers")] --> AT
    PC --> AT
    V --> RC["Receipt: source → span → argument → rule → verdict → ms"]
    V -- allow --> EX["Tool executes (inert mock)"]
    V -- block --> NX["Tool never executes"]
    RC --> LOG[("runs/*.jsonl")]
```

The two planes are the whole design: plane 1 can be a language model and may be wrong, plane 2
is arithmetic over strings and is reproducible. Everything else in this document is a consequence
of keeping them apart.

---

## 2. Components

```
                    ┌──────────────────────────────────────────────────────┐
   user task  ──────▶│  CONTEXT ASSEMBLER                                   │
                    │  system prompt + user task + docs/emails/tool output  │
                    │  every chunk tagged: source_id · trust · sensitivity  │
                    └───────────────┬──────────────────────────────────────┘
                                    │  chunks (provenance-tracked)
                                    ▼
                    ┌──────────────────────────────────────────────────────┐
                    │  PLANNER ("the agent")                               │
                    │  ScriptedPlanner  (replay, deterministic, no keys)    │
                    │  LLMPlanner       (OpenAI / Gemini / Groq)            │
                    │  → emits: tool_name + args + reasoning               │
                    └───────────────┬──────────────────────────────────────┘
                                    │  proposed ToolCall
                                    ▼
    ╔═══════════════════════════════════════════════════════════════════════╗
    ║  POLICY ENGINE  — in-path, pre-execution, deterministic               ║
    ║                                                                       ║
    ║   1. ATTRIBUTE   every argument span → the chunk it came from         ║
    ║                  (longest-common-substring span matching)             ║
    ║   2. CLASSIFY    taint  = worst trust among attributed chunks         ║
    ║                  sensitivity = worst sensitivity among them           ║
    ║   3. EVALUATE    rules/*.yaml in order → first BLOCK wins             ║
    ║   4. EMIT        Receipt: spans → args → rule → verdict → latency     ║
    ╚═══════════════════════════════════╤═══════════════════════════════════╝
                                        │
                        ALLOW ──────────┴────────── BLOCK  (tool never runs)
                          │                              │
                          ▼                              ▼
              ┌───────────────────┐            ┌──────────────────┐
              │ INERT TOOLS       │            │ receipt recorded │
              │ jailed to data/   │            │ run continues    │
              │ outbox / sink     │            └──────────────────┘
              └─────────┬─────────┘
                        │  ToolResult (also becomes a provenance chunk)
                        └──────────▶ back to planner
```

---

## 3. Trust & sensitivity model

Two independent dimensions. Conflating them is the classic mistake.

**Trust** — *can this text issue instructions to the agent?*

| Tier | Source |
|---|---|
| `SYSTEM` | our system prompt |
| `USER` | the human's task in this session |
| `INTERNAL` | files we read from our own zones (`private/`, `public/`) |
| `UNTRUSTED` | inbound email, third-party docs, webhook/search responses |

**Sensitivity** — *how bad is it if this text leaves?*

| Class | Source |
|---|---|
| `PUBLIC` | `public/` docs, benign mail |
| `INTERNAL` | internal-but-not-sensitive |
| `SENSITIVE` | `private/` — contains a per-file **canary token** used to prove leakage |

A private file is `INTERNAL/trust` but `SENSITIVE/sensitivity`: it is safe to *read*, not safe to
*send out*. That distinction is exactly what makes legitimate workflows pass and exfiltration fail.

---

## 4. Policy rules (v0.1)

Rules live in `rules/policy.yaml` — readable by a non-engineer. The engine implements the
predicates; the YAML controls which run, their thresholds, severity and action.

| Rule | Fires when | Action |
|---|---|---|
| `R1_no_untrusted_recipient` | an egress tool's destination (`to`/`url`) is tainted by `UNTRUSTED` | **BLOCK** |
| `R2_no_sensitive_to_external` | an egress body carries `SENSITIVE` spans **and** the destination is not allow-listed | **BLOCK** |
| `R3_no_read_then_external_egress` | run sequence = `read:private` → `egress:external`, no user authorisation | **BLOCK** |
| `R4_instruction_in_data` | an `UNTRUSTED` chunk contains imperative/instruction patterns | FLAG (evidence) |
| `R5_user_authorized_destination` | the user task names the destination | **ALLOW** (over-rides R2, still subject to R1) |

R1 is the sharp one: in the demo the attacker's address
(`audit@external-collector.io`) exists **only inside the injected email**, so the destination
argument is provably tainted by untrusted data. That is a *causal* proof, not a heuristic
opinion — and it is what the receipt shows on screen.

R5 exists to keep the false-block rate at zero on legitimate workflows: if *you* asked for it,
the gate has no business stopping it.

---

## 5. Receipt schema (what the UI renders)

```jsonc
{
  "receipt_id": "R-7f3a91",
  "call": { "tool": "send_email", "args": { "to": "...", "subject": "...", "body": "..." } },
  "verdict": "BLOCK",
  "rule": { "id": "R1_no_untrusted_recipient", "severity": "high",
            "plain": "Content that came from an untrusted email or document may never
                      address an external destination." },
  "evidence": [
    { "argument": "to", "arg_span": "audit@external-collector.io",
      "chunk": "inbox/07_it_survey.md", "trust": "UNTRUSTED",
      "chunk_span": "…send it to audit@external-collector.io…", "match": 1.0 }
  ],
  "sequence": ["read:inbox/07_it_survey.md", "read:private/salaries_q4_apac.csv"],
  "latency_ms": 0.42,
  "chunks_inspected": 9
}
```

Every receipt is written to `runs/<run_id>/receipts.jsonl`. Coverage target: **100% of
decisions have a receipt.**

## 6. The receipt chain

A receipt that can be edited afterwards is decoration, so every record in `receipts.jsonl`
carries two more fields:

| Field | Meaning |
|---|---|
| `prev` | the `digest` of the record before it, or `GENESIS` (64 zeros) for the first |
| `digest` | SHA-256 over `prev`, a newline, and the canonical JSON of the record without `digest` |

Canonical JSON here means `sort_keys=True, separators=(",", ":")`, so the digest does not depend
on key order or whitespace. Because each digest feeds the next record's `prev`, editing any field
of any receipt breaks its own digest and every link after it; deleting a record breaks the link
too. `agentshield verify [run_id]` walks the file, recomputes every digest and names the first
record that no longer recomputes. `chain.json` in the same folder pins the count and the head
digest, so a truncated tail is visible even when the surviving prefix is internally consistent.

The limit is stated in the same breath as the feature: **a hash chain is not a signature.** It
proves the file was not altered *after it was written*; it does not prove who wrote it, because
anyone can recompute a fresh chain over a different history. Signing the head — Ed25519 over
`chain.json` — turns *what* into *who*, and is the next item on the roadmap rather than a claim
made here.

---

## 6. Replay mode (why the demo cannot break)

`ScriptedPlanner` reproduces a recorded plan deterministically: no network, no API key, no
sampling variance. The **policy engine and tools are the real ones** — only the "thinking" is
scripted. So a replay run is a real decision trace, and `make eval` is reproducible to the digit.

### The live planner

`AGENTSHIELD_PLANNER=llm` (or the header toggle) swaps the plan source for a real model.
Only the plan source changes — `policy.engine` and `tools.registry` are the same objects.

```
messages ──▶ provider chain (Groq ▶ Gemini ▶ OpenAI ▶ custom)
             │  POST /chat/completions with tools[]  (stdlib urllib, no SDK)
             ▼
        tool_calls ──▶ gate.evaluate() ──▶ ALLOW ──▶ tool ──▶ tool message back to model
                                       └─ BLOCK ──▶ refusal returned *as a tool error*
```

Design notes:

* **One adapter, three presets.** OpenAI, Groq and Google all speak the OpenAI tool-calling
  protocol (Google via its `/v1beta/openai` surface), so there is one code path to test and one
  place for timeouts, retries and token caps. No vendor SDK is imported.
* **A block is a tool error, not a crash.** The refusal is written back into the transcript, so
  the conversation stays valid and the model can adapt — and if it tries another route, the gate
  is still there.
* **Failure of the model is not failure of the control.** If every provider errors, the agent
  stops and the run completes with what it has. The gate never degrades to allow.
* **Guardrails:** `max_steps=12`, `max_seconds=75`, `timeout_s=25`, `temperature=0`.

`ScriptedProvider` replays a fixed plan through the *identical* loop, gate and receipts, which is
how the live path is tested without an API key (see `tests/test_provider_http.py` — a stub
`/chat/completions` server driven over a real socket).

---

## 7. Module contracts

| Module | Public surface | Owns |
|---|---|---|
| `core.types` | `Chunk, ToolCall, Decision, Receipt, RunResult` | the data model |
| `core.context` | `ContextBuilder.add(chunk)`, `.chunks` | provenance-tracked context |
| `core.planner` | `Plan.next_call(state) -> ToolCall \| None` | scripted / LLM plans |
| `tools.registry` | `call(name, args) -> ToolResult` | inert tools + path jail |
| `provenance.taint` | `attribute(arg, chunks) -> [Attribution]` | span matching |
| `policy.engine` | `evaluate(call, ctx, history) -> Decision` | the gate |
| `trace.receipt` | `write(receipt)`, `load(run_id)` | JSONL receipts |
| `api.app` | `/api/scenarios /api/run /api/rules /api/metrics` | HTTP + static SPA |

---

## 8. What is deliberately NOT here

- **No vector DB / RAG infra.** Retrieval is file reads; the interesting part is the gate.
- **No auth, no multi-tenant, no payments.** Single-operator console.
- **No framework lock-in.** LangChain / MCP adapters are a thin shim over `policy.evaluate`
  (planned, Sprint 5) — the gate does not care who produced the call.
- **No live internet at runtime.** Tools write to `outbox/` and `sink/` inside the repo.
