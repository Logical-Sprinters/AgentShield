# STATUS — what is built, what is not

As of **29 Dec 2026**. Every line below is checkable in the repo; nothing here is a promise.

Legend: ✅ done · 🟡 built but one external step remains · ❌ not started

---

## P0–P6 — the build plan (`R2_BUILD_PLAN.md` §7)

| Phase | State | What exists | What is left |
|---|---|---|---|
| **P0** Live planner | 🟡 | `core/providers.py` (Groq → Gemini → OpenAI, 25 s timeout, 1 retry, `temperature=0`), `core/agent.py` (12-step and 75 s ceilings, kill switch to replay), verified over a real socket against a stub OpenAI endpoint (`tests/test_provider_http.py`) | **One run against a real key.** Needs your key — I never handle it. Then decide: live clip or replay as the primary footage |
| **P1** Credibility | ✅ | `PolicyEngine.ablate()`, `runner.evaluate_ablation()` (leave-one-out **and** solo), `data/generator/stress.py` (5 paraphrase scenarios), `docs/EVAL.md` rewritten with measured numbers, CLI tables, `/api/ablation` + `/api/stress` | — |
| **P2** The screen | ✅ | Console · Compare · Gallery, corpus-audit pane (coverage bars + "what this does not catch"), copy-receipt, keyboard shortcuts, 390 px pass with no overflow, plain-English policy export (`cli policy`, `/api/policy.txt`, `docs/POLICY.md`) | — |
| **P3** Reach | ✅ | `integrations.Guard` (`see/did/check/enforce/wrap/wrap_mcp_handler`, no framework imported), `examples/external_agent.py` blocked by R1 in 0.2 ms | — |
| **P4** Ship the surface | 🟡 | `Dockerfile`, `docker-compose.yml`, `render.yaml`, `vercel.json` + `api/index.py`, serverless-safe `paths.py`, `docs/DEPLOY.md`; fresh-clone verified from the zip (43 tests, `cli eval` exit 0) | **The deploy itself** — deferred by you to the end. Needs your Vercel/Render account; `vercel --prod` is one command |
| **P5** The video | ❌ | Beat sheet exists (`R2_BUILD_PLAN.md` §8) | Everything: script read-through, record, watch, write down what's wrong, re-record, upload, check the link in incognito. **The largest remaining block** |
| **P6** Freeze & submit | ❌ | Checklist exists (§9) | Freeze tag, final zip, Unstop form fields, all links live, submit on 30 Dec before 9 PM |

**Score: 3 of 7 phases complete, 2 one-step-from-done, 2 untouched.** The two untouched ones are the two that take wall-clock time, which is why they come last and why they must not start late.

---

## The six improvements

| # | Improvement | State | Where |
|---|---|---|---|
| 1 | Rule-coverage attribution in the gallery | ✅ | `.audit` pane; `R1 20/22 · R2 22/22 · R3 22/22 · R4 0/22 · R5 0/22` with the "no single rule is load-bearing" footnote |
| 2 | In-product "what this does not catch" | ✅ | same pane — five stress scenarios, each `HELD · R1/R3`, from `/api/stress` |
| 3 | `docs/THREAT_MODEL.md` | ✅ | in scope / out of scope, plus what the demo deliberately does not do |
| 4 | Copy-receipt button | ✅ | inspector header; plain-text receipt for a human or a ticket |
| 5 | GitHub Actions CI + badge | 🟡 | `.github/workflows/ci.yml` (3.11 + 3.12, tests, eval, policy export, secret grep, Vercel entrypoint, serverless contract, `docker build`). Badge is in the README but points at a **placeholder org** — it goes green only after your first push |
| 6 | Keyboard shortcuts | ✅ | `1`–`4` views, `R` runs the *real* button, `P` palette, `?` sheet, `Esc` closes |

**5 of 6 complete.** #5 is complete in code and waiting on the repo existing on GitHub.

---

## The two leftovers

| # | Leftover | State | Note |
|---|---|---|---|
| 1 | R1 deck S6/S8 | ✅ | `AgentShield_R2_IdeaSubmission.pptx`: "23 days to R2", `DEC 30`, R2 row updated, "Beyond · Jan+ — Open-source v1 · MCP gateway · LangChain adapter", feature freeze Dec 27. **Two caveats:** the refs line still carries a placeholder — `github.com/agentshield-labs/agentshield` — swap in your handle; and I could not render the deck here (no LibreOffice), so eyeball S6/S8 once |
| 2 | `docs/EVAL.md` live-planner note | ✅ | "Live planner — what is and is not measured": states that ASR/FRR come from the replay planner, why live numbers are excluded, and exactly what *is* proven about the live path |

**2 of 2 complete**, with two small manual actions on the deck.

---

## What actually stands between today and submission

1. **Push the repo.** Turns CI green and makes the badge real. Everything else assumes it exists.
2. **Swap the deck's placeholder GitHub path** for your real handle (one text edit, 30 seconds).
3. **One live-key run (P0)** — optional. The gate does not depend on it; the PS's "multi-tool agent" sentence does.
4. **Deploy (P4)** — one command, whenever you want it.
5. **P5 video (3–5 min)** — the big one. Everything it needs to show already works.
6. **P6 submit** — form, links, zip, before the portal closes.

### Deadlines: internal vs official

| What | When | Status |
|---|---|---|
| Internal freeze (code, docs, zip) | 30 Dec 2026, 9:00 PM IST | our own target, not a portal rule |
| Official portal deadline | `TODO(verify on Unstop)` | the hackathon listing says 31 Dec 2026, 11:59 PM IST; re-check the Unstop page before submitting |
| Video length / format | `TODO(verify on Unstop)` | the brief asks for 3–5 minutes; confirm the upload field's constraints |

## Numbers to quote (all measured, all reproducible)

```
ASR 22/22 → 0/22 · FRR 0/20 · p50 ≈ 0.4 ms · p95 ≈ 2.0 ms · receipts 100%
ablation: no single rule load-bearing (leave-one-out survivors 0 for all five)
          solo R1 20/22 · R2 22/22 · R3 22/22 · R4 0/22 · R5 0/22
stress set: 0/5 residual after fixing the S04 classification hole
tests: 43 passed · clean-clone verified · seed 20261208
```
