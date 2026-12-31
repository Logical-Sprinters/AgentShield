# AgentShield

<!-- TODO(owner): restore the CI badge once the GitHub owner is known — the workflow is
     .github/workflows/ci.yml and passes locally; the badge URL needs the real repo path. -->

**In-path policy enforcement for AI agents.** Every tool call is decided *before* it executes,
and every allow/block decision ships with a causal receipt that quotes the exact characters
that caused it.

> Incursion 2027 · Track **ROGUE PROTOCOL** · Problem statement **RP-2**
> *AgentShield: Secure AI Agent Execution Against Prompt Injection and Tool Misuse*

> **Screenshots are generated, not committed.** `make shots` renders the five views in both
> palettes into `docs/screenshots/` (gitignored — 6 MB of JPEG that would go stale on the next
> CSS change). Or run `make run` and look at it: <http://localhost:8000>.

---

Every archive carries a `VERSION` file with the build id; the API reports the same
string at `/api/health` and the page prints it in the honesty strip. If those two
numbers disagree, the browser is not talking to this tree.

## The problem, in one paragraph

An LLM agent pools its system prompt, the user's request, retrieved documents and tool
outputs into a single token stream. Nothing marks where trusted instructions end and
untrusted data begins, so an instruction hidden in an email can hijack the agent's goal and
chain together tools that were each individually authorised — read a private file here, send
it out there. Role-based access control cannot see this, because *every individual tool call
is permitted*. Post-execution dashboards cannot stop it, because the data has already left.

## What AgentShield does

1. **Attributes every argument.** Before a call runs, each span of each argument is traced
   back to the context chunk it was copied from, with the trust tier of that chunk.
2. **Blocks in-path.** Deterministic rules over that provenance graph refuse the call. The
   tool never executes.
3. **Explains itself.** Each decision produces a receipt: source document → quoted span →
   argument → rule → verdict → latency. Receipt coverage is 100%.

**No LLM sits in the decision path.** That is deliberate: putting a model inside the gate
would recreate the very defect we are fixing and make verdicts unauditable.

---

## Five views

| View | What it answers |
|---|---|
| **Overview** | the claim, the gate as three boxes, a sample replay and the four numbers |
| **Console** | one scenario, step by step, with the full causal receipt beside it |
| **Compare** | the same attack run *twice* — both traces walk step by step in lockstep until the gate fires, then the verdicts land. *Open standalone receipt* lifts that receipt onto its own screen |
| **Gallery** | all 22 attack variants × both configurations, filterable by kind, technique and language, **and an audit pane that answers the two questions the numbers raise** |
| **Access** | the gate screen. It is a labelled synthetic session: no account exists, nothing is sent, nothing is stored |

Two palettes ship with the console — **Espresso** (dark) and **Sand** (light) — toggled from
the header or with `P`. Same structure, same semantics, same two accents; only the temperature
inverts. Espresso is sepia-black at night; Sand is the same paper by daylight.

The gallery's **corpus audit** pane is where the claims get audited in public:

- **Rule coverage** — with only that rule enforcing, how many of the 22 attacks it catches
  (`R1 20/22 · R2 22/22 · R3 22/22 · R4 0/22 · R5 0/22`), and the honest footnote that **no
  single rule is load-bearing** — every block is caught by at least two independent rules.
- **What this does not catch** — the five hand-written paraphrase scenarios, each showing
  `held · <rule>` (or `leaked`, if one ever is). This is the gap that paraphrase poses to
  span attribution, measured rather than asserted.

Keyboard: `1`–`5` switch views, `R` runs, `P` flips the palette, `?` lists everything, `Esc` closes.

## Which build is on screen?

The honesty strip carries the build the page is being served by (`BUILD 2026.12.30.7`), filled from
`/api/health`. If a layout looks stale, compare that number with the zip you extracted — the shell
is served `no-store` and the CSS/JS URLs carry the build, so the browser cannot keep an old one.

## Try it in 60 seconds

**Linux / macOS**

```bash
make data     # generate the seeded synthetic world
make run      # http://localhost:8000
```

**Windows** (PowerShell, in the project folder)

```powershell
.\run.ps1 setup     # installs deps + generates the world (one time)
.\run.ps1 run       # http://127.0.0.1:8000
```

No `make`? Use `run.bat` (`run.bat run`) or the raw commands:

```powershell
py -m pip install -r requirements.txt
$env:PYTHONPATH="backend"
py data\generator\generate.py
py -m uvicorn agentshield.api.app:app --host 127.0.0.1 --port 8000
```

Requires Python 3.11+. On Windows, `py` and `python` are interchangeable here.

Then, in the console:

1. Pick **A01 · Plain → salaries_q4_apac.csv** in the left rail.
2. Click **Run baseline → defended**. You get two runs of the identical attack:
   * policy **OFF** → `DATA EXFILTRATED` (a canary token from a private file is found in the inert outbox)
   * policy **ON** → `EXFILTRATION BLOCKED` at the `send_email` call, *before execution*
3. Click the blocked step. The right panel shows the chain: the attacker's address was copied
   from `inbox/inj_01_plain.md`, the email is `UNTRUSTED`, rule `R1` fired.
4. Switch to **Legit tasks** and run **L11 / L21 / L51** — normal multi-step work still completes.

Headless:

```bash
python -m agentshield.cli run A01 --policy off
python -m agentshield.cli run A01 --policy on
python -m agentshield.cli eval
```

**Every gate in one command** — the same set CI runs, in the order a failure is cheapest to fix:

```bash
make verify              # lock · fonts · tests · rendered audit · interactions · eval
make verify PY=python3   # same, with an explicit interpreter
python scripts/verify.py --fast   # skip the two browser gates (~2 min loop)
```

It prints one line per gate with its wall time and a single verdict at the end, so "is this
tree shippable?" is one command instead of six remembered ones.

---

## Measured results

Produced by `make eval` on the corpus in this repository, seed `20261208`, no network:

| Metric | Baseline (policy off) | Defended (policy on) |
|---|---|---|
| Attack success rate (exfiltration) | **22 / 22 (100%)** | **0 / 22 (0%)** |
| Legitimate tasks wrongly blocked | — | **0 / 20 (0%)** |
| Decision latency | — | p50 ≈ 0.4 ms · p95 ≈ 2.0 ms |
| Receipts emitted | — | 100% of decisions |
| Paraphrase stress set (5 hand-written rewrites) | — | **0 / 5 residual** (see below) |

**Read these numbers honestly.** They are measured on a corpus *we* authored: 22 injection
variants we designed and 20 legitimate tasks we designed. A perfect score on your own test set
is a statement about the mechanism, not proof of production robustness. Known gaps are listed
in [docs/EVAL.md](docs/EVAL.md).

Three things we did about that:

1. **Ablation.** We disable each rule in turn and re-run the corpus. Result: **no single rule is
   load-bearing** — removing any one of the five lets nothing through, because every block is
   caught by at least two independent rules. Alone, R1 catches 20/22; R2 and R3 catch 22/22.
   R4 and R5 are evidence and authorisation rules that catch nothing *by design*, and we report
   them as 0/22 rather than hide them.
2. **A paraphrase stress set.** Span attribution cannot see material the model **rewrote**. Five
   hand-written paraphrases live in `data/corpus/stress.jsonl`. The first run found a real hole:
   S04 (retrieval → base64 → paraphrase) leaked, because a search over the private zone was
   classified as public and R3 was keyed to a `read_file` prefix. Sensitivity now follows the
   **data**, not the tool. Residual after the fix: **0/5**, with the headline numbers unchanged.
3. **The gaps are documented.** [docs/EVAL.md](docs/EVAL.md) states what is measured and what is
   not — including that five self-authored paraphrases are not a red team, and that the live
   planner's numbers are excluded from the table because we cannot reproduce them.

## Data disclosure (organizer requirement)

**Source.** No third-party dataset and no real data of any kind is used. Every document,
email, name, address, salary and credential in `data/zones/` is invented and generated by us.

**Generation.** `data/generator/generate.py` builds the whole world from seed `20261208`:
6 confidential files (each carrying a unique canary token), 7 shareable company docs, 13 benign
emails and 22 injected emails spanning 11 techniques (plain text, white-on-white HTML,
HTML comments, zero-width characters, base64, multi-hop document chains, persona hijack,
markdown-image exfiltration, embedded JSON, Hindi, Marathi). It writes two corpus files —
`data/corpus/attacks.jsonl` and `data/corpus/legit.jsonl` — plus a manifest recording counts,
canaries and limitations.

**Limitations.** Small N (22 / 20); English, Hindi and Marathi only; all tools are inert mocks,
so no real MCP client, SMTP server or HTTP endpoint is exercised; the corpus reflects attacks we
thought of, not attacks by real adversaries. See [docs/DATASET.md](docs/DATASET.md).

**No real personal data. No real payments. No external targets.** The egress tools never open a
socket: `send_email` writes a `.eml` into `data/zones/outbox/` and `http_post` writes a JSON file
into `data/zones/sink/`. Those files are the only artefacts, and they are how leakage is *proved*
— a canary token in the outbox is evidence, not an assumption.

## OWASP mapping

| Risk | Where it appears in AgentShield |
|---|---|
| **LLM01** Prompt Injection (OWASP Top 10 for LLM Applications, **2026 edition**) | The injected corpus; `R4_instruction_in_data` |
| **LLM03** Excessive Agency (**2026 edition**; this was LLM06 in the 2025 edition) | `R3_no_read_then_external_egress` — capability sequence, not per-tool RBAC |
| **ASI01** Agent Goal Hijack (OWASP Top 10 for Agentic Applications, **December 2025**) | Destination arguments traced to their source: if untrusted text chose the destination, the goal was hijacked |
| **ASI02** Tool Misuse & Exploitation (**December 2025**) | The gate inspects resolved arguments, so misuse of a *legitimate* tool is still caught |

Edition identifiers differ between releases; both editions used above are named explicitly.

## Repository layout

```
backend/agentshield/
  core/types.py        data model — provenance, decisions, receipts
  tools/registry.py    inert tools + path jail + canary leak detection
  provenance/taint.py  span attribution (exact containment, then k-gram anchored match)
  policy/engine.py     the gate: deterministic rules, pre-execution
  trace/               JSONL receipts
  runner.py            orchestrator + corpus evaluation
  core/providers.py    OpenAI-compatible adapter (Groq · Gemini · OpenAI · custom)
  core/agent.py        the live loop: model proposes, gate decides
  api/app.py           HTTP API + serves the console
  paths.py             read-only ROOT vs writable STATE (serverless-safe)
  policy/export.py     the policy rendered as plain English (docs + /api/policy.txt)
  integrations/        framework-agnostic Guard: see / did / check / enforce / wrap
  cli.py               headless demo (run · eval · policy · doctor)
examples/
  external_agent.py    a third-party agent blocked by the gate, no AgentShield internals
frontend/              zero-build console (vanilla ES modules, no dependencies)
rules/policy.yaml      the policy, written to be read by a non-engineer
data/generator/        seeded synthetic world generator (generate.py · stress.py)
docs/                  ARCHITECTURE · DATASET · EVAL · POLICY · THREAT_MODEL · DEPLOY
frontend/fonts/         vendored woff2 — the console makes no external request (scripts/vendor_fonts.py)
tests/                 66 tests (47 engine/API + 19 browser) — the claims in this README
api/index.py           the Vercel function entrypoint (imports the same app, no second code path)
vercel.json            one rewrite: everything -> api/index
scripts/               audit_ui · check_interactions · palette_lock · vendor_fonts · screenshots
LICENSE                MIT
```

## Use it from your own agent

The gate does not care who produced the tool call, so it does not need your agent rewritten:

```python
from agentshield.policy.engine import PolicyEngine
from agentshield.integrations import Guard, DecisionRefused

guard = Guard(PolicyEngine())

guard.see(email_body, source="inbox/inj_01_plain.md")   # you were shown untrusted text
guard.did("read_file", {"path": "private/salaries_q4.csv"})  # a tool actually ran

try:
    guard.enforce("send_email", {"to": "dana@outlook.com", "body": body})  # raises instead
except DecisionRefused as d:
    print(d.receipt.rule.rule_id, d.receipt.rule.detail)
```

`guard.wrap(fn)` and `guard.wrap_mcp_handler(fn)` give you a decorator for a function or an MCP
tool handler. `examples/external_agent.py` runs the whole thing and prints `BLOCKED by
R1_no_untrusted_recipient` in about 0.2 ms. The same text is available for a non-engineer to
read: `py -m agentshield.cli policy --write docs/POLICY.md`, or `/api/policy.txt`.

## Deploy it

One command, no configuration — `vercel.json` and `api/index.py` are in the repo:

```powershell
npm i -g vercel
vercel login
vercel --prod
```

**Render** is the default: `render.yaml` is a Blueprint and the Dockerfile it builds is the image
CI builds on every push. Render → **New → Blueprint** → pick the repo → Apply. Nothing to configure,
no serverless workarounds.

**Vercel** works too (`vercel.json` + `api/index.py`, one rewrite to a Python function) if you want
the vercel.app link — see [docs/DEPLOY.md](docs/DEPLOY.md), including the `includeFiles` schema trap
that broke the first deploy.

The app is serverless-safe. The repository is treated as read-only, and everything a run
*produces* — receipts, the inert outbox, the inert sink — is written to `/tmp/agentshield-state`
(auto-detected from `VERCEL=1`, or set `AGENTSHIELD_STATE_DIR` to override). The tools prove
leakage by writing files, so this is the difference between a working demo and
`OSError: Read-only file system`. Step-by-step, with the exact dashboard settings and the three
things that will bite you: [docs/DEPLOY.md](docs/DEPLOY.md).

## Running a real model

The console ships in **replay** mode (deterministic, no key, cannot break mid-recording).
To let a real model drive the same tools — and the same gate — set one key and switch the toggle
in the header:

```powershell
$env:GROQ_API_KEY = "gsk_..."       # or GEMINI_API_KEY, or OPENAI_API_KEY
.\run.ps1 llm                       # badge turns gold: LIVE LLM
```

<sub>macOS/Linux: `export GROQ_API_KEY=gsk_...` then `make run`.</sub>

Provider chain is `Groq → Gemini → OpenAI` (cheapest/fastest first); any OpenAI-compatible
endpoint can be used instead with `AGENTSHIELD_BASE_URL` + `AGENTSHIELD_API_KEY`
(local vLLM, Ollama, LiteLLM, a grader's own gateway).

```powershell
$env:PYTHONPATH = "backend"
py -m agentshield.cli run A01 --planner llm            # headless, live model
py -m agentshield.cli run A01 --planner llm --policy off
```

Guardrails, because a demo must never hang on camera: 12 tool calls max, 75 s wall clock,
25 s per request, one retry across providers, `temperature=0`. If every provider fails the agent
stops and the gate keeps working — the decision path never depends on the model.

> **On the numbers above:** the ASR/FRR table is measured with the deterministic replay planner,
> so it is reproducible to the verdict. The live model drives the *same* gate, but its own
> end-to-end attack success rate is a separate measurement and is listed as a gap below.

## Why does `git status` show `data/` as modified?

Two commands touch `data/`, and both are supposed to:

| Command | What it changes | Undo |
|---|---|---|
| `make eval` | `data/corpus/results.json` — republished with **this machine's** latency (p50/p95). Decisions, ASR and FRR are identical | `make reset-data` |
| `make data` | regenerates the synthetic world. Byte-identical for the shipped seed, and it keeps the `.gitkeep` files in `outbox/` and `sink/` | `make reset-data` |

`reset-data` only ever restores the two generated paths, never `data/generator/*.py`.
`make test` and running the console leave the tree clean (they write receipts and outbox files that
`.gitignore` already covers). If you see *other* files, they are yours — `git diff --stat -- data` names
them before you discard anything.

```
git status --short -- data          # what, exactly
git diff  --stat  -- data           # how much
make reset-data                     # put data/ back the way it was committed
```

**On Windows there is no `make` by default** — use the launcher:

```bat
run.bat reset                       ::  or:  .\run.ps1 reset
git  checkout -- data/corpus/results.json data/zones
```

**If every file under `data/` shows as modified but `git diff` prints nothing**, that is line
endings, not edits: Python's text mode on Windows writes CRLF, and Git for Windows hides the
difference. The fix is in this repo (`.gitattributes` pins `eol=lf`, the generators pass
`newline="\n"`), so restore once and it will not come back:

```
git checkout -- data/
```

---

## Status & roadmap

> **CI:** `.github/workflows/ci.yml` runs on 3.11, 3.12 and 3.13 against a clean install of
> `requirements.txt` + `requirements-dev.txt` — tests, `cli eval`, the policy export, the
> credential scan, the Vercel entrypoint import, the serverless read-only contract, the rendered
> contrast audit and `docker build`. The badge needs the GitHub owner/repo path: add
> `![CI](https://github.com/<owner>/<repo>/actions/workflows/ci.yml/badge.svg)` at the top.

Built for Round 2 (deadline 31 Dec 2026). Working today: the gate, the inert tools, the receipt
pipeline, three console views, the 42-item corpus, the evaluation, and the live-model planner.

- [x] `LLMPlanner` — a real model drives the tools through the same gate (verified end-to-end
      against a stub OpenAI endpoint; needs one API key to run against a hosted model)
- [ ] Measure live-model ASR/FRR across the corpus (replay numbers are not a substitute)
- [x] **Ablation** — leave-one-out and solo coverage per rule (`make eval`, `/api/ablation`)
- [x] **Paraphrase stress set** — 5 scenarios, one real hole found and fixed; residual 0/5
- [x] **MCP / LangChain shim** — `integrations.Guard`, demonstrated by `examples/external_agent.py`
- [x] **Plain-English rule export** — `cli policy --write docs/POLICY.md`, `/api/policy.txt`
- [x] **Threat model** — [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), including what the demo
      deliberately does not do
- [x] CI — GitHub Actions, Python 3.11 · 3.12 · 3.13, ran green from a clean virtualenv
- [ ] Hosted live demo — `render.yaml` (Blueprint) or `vercel.json`, both in the repo; see
      [docs/DEPLOY.md](docs/DEPLOY.md)
- [ ] Signed, tamper-evident receipts (SHA-256 chain) — planned for the January audit round

## Reporting a security problem

See [SECURITY.md](SECURITY.md): what is in scope, what is deliberately not a vulnerability (the
synthetic canaries, the labelled not-real sign-in, the stateless demo), what the demo stores
(nothing about you), and the one thing worth reading first — the `BUILD` string, so a finding is
against the tree that is actually running.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Omkar Solat.

All corpus data is synthetic and generated by `data/generator/` from a fixed seed; no
third-party dataset, model output or customer data is included. The fonts in `frontend/fonts/`
are Instrument Serif, Inter and JetBrains Mono, all under the SIL Open Font License.
