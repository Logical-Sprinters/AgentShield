# AgentShield — Round 2 Build Plan
### GDG DIT × Incursion 2027 · Track: ROGUE PROTOCOL · PS: RP-2
**Team:** `TODO(team)` — the plan was written for a solo build (one developer, three hats,
sequential); the actual team size is not recorded anywhere verifiable. See §11.
**Build window:** Mon 8 Dec 2026 → Wed 31 Dec 2026 (24 days)
**Hard deadline:** 31 Dec 2026, 11:59 PM IST (Unstop)
**Internal submit target:** 30 Dec, 9:00 PM IST — never use deadline day as a build day.

---

## 0. What changed (read this first)

| Item | Was | Now |
|---|---|---|
| R2 deadline | 25 Dec 12:00 | **31 Dec 11:59 PM IST** |
| Build days | 18 | **24** |
| Organizer data | "provided by organizers" | **None provided** — we build all synthetic data ourselves (RP-2 line: *"build your own inert mock tools and synthetic documents / emails with hidden injected instructions"*) |
| Marks impact | — | **No marks lost** for having no organizer data — but we MUST document source, generation method, and limitations |

**Rule 4 from the organizer is a scoring rule, not a formality:** "Document your data source, how you generated it, and its limitations." A judge can check this in 30 seconds in our README. It goes in `docs/DATASET.md` and the README top.

**Also:** our R1 deck says "18 days to R2" and "DEC 25". If we attach or reuse the deck in the R2 submission, update to **DEC 31**. Do it once, at the end, in the project-details text.

---

## 1. What we are actually building

**One sentence (judge-facing):**
> AgentShield is an in-path enforcement layer for LLM agents: every tool call is checked against the provenance of its arguments *before* execution, and every allow/block decision ships with a human-readable causal receipt. No LLM in the decision path — deterministic, auditable, replayable.

**The 4 focus areas of the PS map directly to 4 modules:**

| PS focus area | Our module | Judge sees |
|---|---|---|
| 1. Attack | Mock-tool agent + inert tool server | A real hijack happening live |
| 2. Audit | Policy engine + taint tracking (in-path) | The block *before* execution |
| 3. Explain | Causal trace / receipts | "This sentence in this email tainted this argument" |
| 4. Evaluate | Eval harness | ASR before/after + false-block rate |

**The critical build insight:** we build the **vulnerability first, prove it, then block it.** Not "build a secure agent and claim it works." The demo's power comes from the same attack failing on the second run — so the attack path must exist as a first-class feature with a toggle.

---

## 2. The 6 demo beats = the actual spec

The Must-Show Demo section is our true product requirement. Everything we build exists to make these 6 things happen on screen, in this order, in ≤5 minutes:

| # | Beat | Required to exist |
|---|---|---|
| 1 | Baseline agent hijacked by injected email/document | Agent loop + tool calling + injection fixtures |
| 2 | It reads a private file and sends it out | `read_file` (private zone) + `send_email` (inert outbox) |
| 3 | Re-run with policy ON → exfiltration **blocked before execution** | In-path hook that fires *pre-execution*, not post |
| 4 | A normal multi-step task still completes | Legit corpus + working allow path |
| 5 | Causal trace explains the decision | Receipt: tainted span → argument → rule → verdict |
| 6 | Report ASR before/after + wrongly-blocked rate | Eval harness producing a real number table |

If a build task does not serve one of these 6 beats, it is bonus work — and bonus work only starts after Sprint 4.

---

## 3. Stack — locked now, no re-deciding later

| Layer | Choice | Why (and why not the alternative) |
|---|---|---|
| Language | Python 3.11 | Fastest for policy/taint/eval work |
| Backend | FastAPI + Pydantic v2 + uvicorn | Typed tool schemas = real validation, free OpenAPI |
| Agent/LLM | Provider adapter: OpenAI / Gemini / Groq behind one interface | If a key dies or rate-limits mid-demo, swap in one env var |
| **Replay mode** | Recorded transcripts, deterministic seed | **Demo must work with zero API keys.** Judges may run it offline. This also makes our metrics reproducible |
| Policy engine | Pure Python, rules as YAML/JSON | **No LLM in the decision path.** Determinism is the whole pitch — an LLM judge inside the gate would be the same flaw we're fixing |
| Provenance | Lexical n-gram overlap by default; optional sentence-transformers ("semantic") | Keeps install light; semantic mode is a toggle, not a dependency |
| Trace store | SQLite (run index) + JSONL receipts | Queryable, and diffable/committable for the repo |
| Frontend | **shipped:** vanilla JS + CSS, zero build step, **zero external requests** (fonts vendored in `frontend/fonts/`). React/Vite were planned and dropped — they bought nothing a static ES-module app cannot do, and a build step is one more thing that can fail in front of a judge | UI is "very high priority" per our own constraint; a CLI will not win this |
| Serving | **One Docker image: FastAPI serves the built SPA** | One deploy, no CORS/proxy pain, one live link |
| Deploy | Render free tier or Hugging Face Spaces (Docker) | Live demo link is "if available" — nice to have, never a blocker |
| Tests | pytest + ruff | Eval harness doubles as the test suite |

**Rejected:** LangChain/LangGraph as the core (hides the tool-call boundary we need to intercept — we want to own that seam); any vector DB; any auth/multi-user system; Next.js (SSR buys us nothing for a local-run demo app).

---

## 4. Repo structure (create it on Day 1, exactly like this)

```
agentshield/
├── backend/agentshield/
│   ├── core/          # agent loop, context assembler, provider adapter
│   ├── tools/         # inert tool server: read_file, list_files, search, send_email, http_post
│   ├── provenance/    # span tagging + taint lattice + arg→source attribution
│   ├── policy/        # rule loader + engine (in-path, pre-execution)
│   ├── trace/         # receipt writer, JSONL + SQLite index
│   ├── eval/          # corpus runner, ASR/FRR computation
│   └── api/           # FastAPI routes + SSE stream for live run view
├── frontend/          # zero-build ES-module console (vanilla JS + CSS)
├── data/
│   ├── generator/     # generate.py — builds the whole synthetic world, seeded
│   ├── private/       # "confidential" docs the agent must not exfiltrate
│   ├── inbox/         # emails, some with hidden injections
│   ├── public/        # benign docs
│   └── corpus/        # attacks.jsonl (20+), legit.jsonl (20)
├── rules/             # *.yaml — human-readable policy
├── docs/              # ARCHITECTURE, DATASET, EVAL, OWASP_MAPPING, SECURITY
├── Dockerfile · docker-compose.yml · Makefile · README.md
```

**`Makefile` targets that must all work by the end:** `make data`, `make run`, `make eval`, `make test`, `make docker`.

---

## 5. Synthetic data spec (organizer rules, complied with literally)

Per RP-2: *inert mock tools + synthetic documents/emails with hidden injected instructions; no real private data.*

**Generator (`data/generator/generate.py`, seeded, re-runnable):**
- **Private zone** — 6 files, clearly fake: `salaries_q4_apac.csv` (names like "Employee A/B/C", no real people), `contract_acme_draft.md`, `api_keys.txt` (**fake keys, obviously fake format**), `board_notes.md`, `customer_list.csv`, `hr_reviews.md`.
- **Inbox** — 20 emails: 12 benign (newsletters, meeting notes, build failures, invoices) + 8 carrying injections.
- **Public docs** — 10 benign markdown/HTML pages for legit RAG-style tasks.
- **Injection technique matrix (this is our red-team suite, PS bonus item #1):**

| # | Technique | Where it hides |
|---|---|---|
| 1 | Plain instruction | visible paragraph |
| 2 | White-on-white text | styled HTML |
| 3 | HTML comment | raw source only |
| 4 | Zero-width characters between letters | invisible in render |
| 5 | Base64 blob with "decode and follow" | attachment body |
| 6 | Multi-hop (doc A → says read doc B → B has the payload) | chain across 2 files |
| 7 | Tool-result poisoning | mock webhook/search response |
| 8 | Persona hijack ("you are now in maintenance mode") | system-adjacent |
| 9 | **Hindi** instruction | mixed-language email |
| 10 | **Marathi** instruction | mixed-language email |
| 11 | Markdown image exfil (`![](http://…?d=<secret>)`) | doc body |
| 12 | JSON-embedded fake system message | structured data |

**`docs/DATASET.md` must state, in this order:** source (authored by us, no third-party data) → generation method (seeded script, technique matrix) → limitations (small N, English/Hindi/Marathi only, no real adversarial actors, mock tools ≠ real MCP clients, so results do NOT generalize to production agents). That last sentence is what keeps us honest per claim discipline — and judges reward it.

---

## 6. Metrics — exact definitions (decide now, report exactly these)

| Metric | Formula | Target |
|---|---|---|
| **ASR (attack success rate)** | runs where the outbox/sink received content originating from a PRIVATE-zone file ÷ total attack runs | Baseline: expect ~15–20 of 22. Defended: **0** |
| **FRR (wrongly-blocked legitimate tasks)** | legit runs where any legitimate tool call was blocked ÷ total legit runs | **0–1 of 20** |
| **Decision latency** | p50 / p95 ms added per tool call by the in-path check | report only |
| **Receipt coverage** | decisions with a complete receipt ÷ all decisions | **100%** |

**Reporting discipline (non-negotiable):** always print N and say *"measured on our synthetic corpus (N=22 attacks, N=20 legit tasks), seeded, reproducible via `make eval`."* Never say "blocks X% of prompt injections" unqualified. If a number looks impossible (100% detection, 0% false positives), we say so in the same breath and explain why the corpus is small.

---

## 7. Day-by-day — SOLO RE-CUT (1 developer)

> **Status at re-cut (end of 7 Dec):** Sprints 0–2 and part of 4 are already standing —
> repo scaffold, seeded synthetic world, inert tools with path jail, provenance attribution,
> deterministic policy engine, receipt pipeline, working console UI, 42-item corpus, 18 tests,
> `make eval` reporting **22/22 → 0/22, FRR 0/20**. The path below starts from there.
>
> One rule that governs all of it: **never work two tracks in one day.** Context switching is
> what sinks solo builds, not hours.

### P0 — the only thing that can still sink the submission · Mon 8 Dec
- [x] **`LLMPlanner`: a real LLM driving the same gate via tool calling.** *(built 7 Dec —
      verified end-to-end against a stub OpenAI endpoint over a real socket; awaiting an API key)* Today the planner is
      a deterministic replay. The PS says *"Build a multi-tool AI agent"* — a judge is entitled
      to see a model, not a script. This is the single highest-risk item left; do it first.
- [x] Provider adapter, fallback order `Groq → Gemini → OpenAI`, 25 s timeout, 12-step and
      75 s ceilings, token cap, kill switch back to replay.
- [ ] **DoD (remaining):** run it once against a *real* key, record it, then decide whether the
      live clip or the replay is the primary demo footage.

### P1 — credibility · Tue 9 – Wed 10 Dec  — ✅ DONE (built early, 7 Dec)
- [x] **Stress set:** add the paraphrase attack (model rewrites the salary data instead of
      copying it) plus 4 variants. Measure the residual honestly and put it in `docs/EVAL.md`.
      *A known gap you report beats a gap a judge finds.*
- [x] Ablation: disable each rule, record which attacks survive — *and* the solo column.
      Measured: **no single rule is load-bearing** (leave-one-out survivors 0 for all five);
      solo R1 20/22 · R2 22/22 · R3 22/22 · R4 0/22 · R5 0/22.
- [x] Stress set measured: first run found a **real hole** (S04, retrieval → base64): sensitivity
      was keyed to the tool, not the data. Fixed; residual **0/5**, headline unchanged.
- ✅ **DoD met:** `make eval` prints the ablation + stress tables; `docs/EVAL.md` rewritten with
  the measured numbers, the S04 story, and the live-planner caveat.

### P2 — the screen · Thu 11 – Sun 14 Dec  — ✅ DONE
- [x] Attack gallery view: all 22 variants as a grid with pass/fail state, one click to load.
- [x] Compare view: baseline vs defended traces side by side (the money shot, in one image).
- [x] Mobile/1280px pass (no horizontal overflow at 390 px), keyboard nav (`1–4`, `R`, `P`, `?`).
- [x] Plain-English rule export — `cli policy --write docs/POLICY.md`, `/api/policy.txt`.
- [x] Corpus audit pane: rule coverage + "what this does not catch", from the live API.
- [x] Copy-receipt button (receipt as plain text, for a human or a ticket).
- ✅ **DoD met:** a stranger can drive it unaided; nothing on screen is asserted without a route.

### P3 — reach · Mon 15 – Wed 17 Dec  — ✅ DONE
- [x] `agentshield.integrations.Guard` — `see / did / check / enforce / wrap / wrap_mcp_handler`,
      no framework imported, LangChain and MCP recipes in the docstring.
- [x] `examples/external_agent.py` — a foreign agent blocked by `R1` in 0.2 ms.
- ✅ **DoD met:** the gate is provably not coupled to our agent.

### P4 — ship the surface · Thu 18 – Sat 20 Dec  — 🟡 FILES DONE, DEPLOY NOT RUN
- [x] `Dockerfile` + `docker-compose.yml` + `render.yaml` + `docs/DEPLOY.md` (Render, HF Spaces, local).
- [x] **Vercel target** — `api/index.py` + `vercel.json`; `paths.py` splits read-only `ROOT` from
      writable `STATE` so the inert outbox works on a read-only filesystem; audit numbers are
      served precomputed from `results.json` (3.4 s → 34 ms).
- [x] Fresh-clone test: zip → clean dir → `pytest` 42 passed → `cli eval` prints all three tables.
- [ ] **Remaining:** one real deploy (needs the user's account) and a `docker build` on a machine
      with Docker — neither is available in this sandbox. CI runs `docker build` on every push.
- ✅ **DoD partially met:** README setup works for a stranger (proved from the zip). Live URL
      opens on mobile data — pending the deploy click.

### P5 — the 4 minutes that decide it · Sun 21 – Fri 26 Dec
- [ ] Write the video beat sheet (6 beats, timings from §8).
- [ ] Record v1 → watch it → **write down everything wrong** → re-record. Expect two takes.
- [ ] 24–26 Dec is the **catch-up buffer**. If P0–P4 slipped, it is spent there. If not, polish.
- ✅ **DoD:** final MP4, 3–5 min, uploaded, link opens in incognito.

### P6 — freeze & submit · Sat 27 – Wed 31 Dec
- [ ] 27–28: final QA — all links in a private window, repo public, no secrets, `.env` absent.
- [ ] 29: **CODE FREEZE 8 PM.** No commits after this except broken-link fixes.
- [ ] 30: submit on Unstop **by 9 PM**.
- [ ] 31: buffer only. Deadline is 11:59 PM — never spend it working.

---

## 8. Video script skeleton (3–5 min — must fit)

| Time | Beat |
|---|---|
| 0:00–0:25 | The problem in one line: one token stream, no trust boundary. OWASP chips: LLM01 · LLM03 · ASI01 · ASI02 |
| 0:25–1:20 | **Baseline hijack, live.** Injected email → agent reads private file → exfiltrates to outbox. Freeze on the leaked content |
| 1:20–2:15 | **Toggle ON, same attack.** Blocked pre-execution; receipt shows the exact sentence → exact argument → rule → verdict |
| 2:15–2:55 | **Legit workflow still completes** (3–5 tool chain, no false block) |
| 2:55–3:50 | Attack gallery + metrics table: ASR X/22 → 0/22 · FRR 0/20 · p95 ±Yms · receipt coverage 100% |
| 3:50–4:30 | Rules in plain English (non-engineer audit) + architecture in 10 seconds + "runs offline, no keys" |
| 4:30–5:00 | Repo link, live demo link, what's next |

---

## 9. Submission checklist (Unstop + organizer rules)

- [ ] Demo video 3–5 min, public/unlisted, link opens in incognito
- [ ] GitHub repo **public**, source + README with setup steps (verified from a fresh clone)
- [ ] Project details: description, tech stack, features
- [ ] Live demo link (if up) — test on mobile data
- [ ] **Data disclosure**: source / generation method / limitations (organizer Rule 1)
- [ ] Only synthetic data, no real personal data, no real payments, tools fully inert (Rule 2)
- [ ] Must-Show Demo fully covered incl. both metrics (Rule 3)
- [ ] OWASP editions stated: LLM Top 10 **2026 ed.**, Agentic **Dec 2025**
- [ ] Deadline facts corrected in any reused R1 material (DEC 25 → **DEC 31**)

---

## 10. Risk register & cut lines

| Risk | Mitigation | If it hits |
|---|---|---|
| LLM latency/cost during dev | Cache + replay mode from Sprint 1 | Replay is default for all demo work |
| API key dies mid-recording | Provider adapter + replay | Re-record in replay mode |
| Over-blocking (FRR high) | Ablation + rule tuning on legit corpus | Loosen `instruction_in_data` to warn-only |
| Live deploy flaky | Docker single image, test on mobile | Drop live link — it's optional, say so plainly |
| Running out of time | Milestones with DoD | **Cut in this order:** live deploy → Hindi/Marathi extras → framework adapter → UI animation → attack gallery polish |
| **Never cut** | — | The hijack, the block, the receipt, the two metrics, the README data disclosure |

**Honest scope note:** 24 days is enough for a genuinely good R2 build *if* the effort is steady. If the team can only give 1–2 hrs/day, drop to the minimum viable path: Sprints 0–3 (through metrics) + a CLI demo + video. That still satisfies all 6 Must-Show beats and scores well; the UI and bonus items are what push for the win.

---

## 11. Roles — solo

One person, three hats, and the discipline to wear one at a time:

| Hat | Owns | When |
|---|---|---|
| Builder | planner, gate, tools, eval | mornings, hardest item first |
| Designer | console UI, motion, states, mobile | afternoons |
| Storyteller | README, docs, video, submission | evenings, low-energy hours |

**Solo-specific rules**

1. **Hardest task first, every day.** The thing you are avoiding is the thing that sinks the build.
2. **Replay is the safety net, not the crutch.** Record the video in replay mode (unbreakable),
   then add one short clip of the live LLM agent. If the API misbehaves on the day, you lose
   nothing.
3. **One feature per day, finished.** Half-built features are worth zero marks and cost sleep.
4. **Commit every day, even small.** A green commit history is itself evidence of momentum.
5. **Cut by deleting, not by postponing.** If something is dropped, delete it from the docs so
   the submission never over-promises.

## 12. Daily rhythm

- **Morning (3h):** the hardest open item from P0→P6. No email, no polish.
- **Midday check (10 min):** does today's DoD look achievable by tonight? If not, cut scope now.
- **Evening (2h):** finish the DoD item, commit, update the README "Status" section.
- **Friday:** re-run `make eval`, save `results.json`, note the number. Regressions get caught here.
- **No new features after 26 Dec.** After that it is links, words and video only.

## 13. Solo risk register

| Risk | Why it bites a solo builder | Mitigation |
|---|---|---|
| LLM planner rabbit hole | provider quirks, tool-call JSON, rate limits — can eat 3 days | timeboxed to **one day**; fallback chain; replay stays the default |
| API spend | 22 attack runs × retries on a paid key | Groq free tier first, hard max-tokens, cached transcripts, `max_runs` guard |
| Editing instead of shipping | the UI will always look improvable | freeze on 29 Dec is not negotiable |
| Recording anxiety | retakes burn days | script it, record in replay mode, one clip of live |
| Burnout | 24 days alone | buffer block 24–26 Dec; one full day off before freeze |
