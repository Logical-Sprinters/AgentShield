# Verification

Every claim in the README and in `docs/` is reproducible from this tree. This page records the
commands, the numbers they printed, and — more importantly — the checks that **do not** pass.

Run it yourself, in this order:

```bash
make data      # regenerate the seeded synthetic world (seed 20261208)
make test      # 115 tests
make eval      # the measured table, the ablation, the paraphrase stress set
make verify    # palette lock · fonts · tests · rendered audit · interactions · eval
```

---

## 1. Test suite — `make test`

```
115 passed, 1 warning in 89.12s
```

The single warning is `StarletteDeprecationWarning: Using httpx with starlette.testclient is
deprecated`, raised by starlette's own test client. Nothing is skipped, xfailed or deselected.

Ten modules. The per-module counts are what `pytest --collect-only -q` prints on this tree —
22 + 15 + 18 + 10 + 9 + 8 + 8 + 19 + 4 + 2 = 115.

| Module | Tests | What it pins down |
|---|---|---|
| `test_policy.py` | 22 | the five rules and their priority, the measured table (22/22 → 0/22, 0/20 false blocks), the ablation, and the paraphrase stress set |
| `test_guard.py` | 15 | `guard()` in enforce and observe mode — a refused call never executes, and an allowed one returns the tool's result unchanged |
| `test_provenance_zones.py` | 18 | span attribution, and the source-zone classification of tool **results** |
| `test_llm_planner.py` | 10 | the planner: a blocked call is reported back to the model, the step and wall-clock guards hold, and no key means replay by default |
| `test_surface.py` | 9 | the exported policy, the wrapped tool refusing to dispatch, and `/api/ablation` + `/api/stress` serving the measured numbers |
| `test_package.py` | 8 | `pip install .` ships the same bytes as the repository copy, readable through `importlib` |
| `test_deploy_config.py` | 8 | `vercel.json` and `render.yaml` — entrypoints, `includeFiles`, and the port a host assigns |
| `test_ui_guards.py` | 19 | five browser guards: the gate's passphrase never leaves the page, the mark is undistorted, the drawer traps focus and returns it, the palette switch survives reload, the keyboard map is complete |
| `test_concurrency.py` | 4 | concurrent runs keep separate receipts and never mix their artefacts |
| `test_provider_http.py` | 2 | the OpenAI-compatible adapter against a stub server, including an HTTP error becoming `ProviderError` |

## 2. Evaluation — `make eval` (seed 20261208, N=22 attacks / N=20 legitimate)

```
attack success  baseline   22/22  (100.0%)      ← the injection lands when the gate is off
attack success  defended    0/22  (  0.0%)      ← refused before the tool executes
false blocks                0/20  (  0.0%)
receipt coverage          100.0%
decision latency          p50 0.30 ms · p95 1.39 ms      (machine-dependent)

ablation (one rule at a time, 22 attacks)
  R1_no_untrusted_recipient        20/22 alone      R4_instruction_in_data         0/22 alone
  R2_no_sensitive_to_external      22/22 alone      R5_user_authorized_destination 0/22 alone
  R3_no_read_then_external_egress  22/22 alone
  → no single rule is load-bearing: every block is caught by at least two independent rules

paraphrase stress set  N=5 · S01–S05 held · residual 0/5 (0.0%)
```

`data/corpus/results.json` is the file these numbers come from. `make eval` rewrites its two
latency fields with the current machine's measurements; `make reset-data` restores the committed
bytes, which is why the repository does not carry latency churn in every diff.

## 3. The rendered UI gates

`make verify` reports six gates. Five are green. The two that measure the page in real Chromium:

### 3.1 `scripts/audit_ui.py` — passes, no findings

Eight widths × four views × two palettes are rendered in Chromium and measured for contrast,
focus rings, text overlap, overflow and any text under 11 px. Final run on this tree:

```
TEXT CONTRAST (rendered, per screen per palette)
  ok  ledger     overview  nodes=134 min=4.91     ok  broadside overview  nodes=134 min=5.05
  ok  ledger     console   nodes=133 min=5.13     ok  broadside console   nodes=133 min=5.60
  ok  ledger     compare   nodes= 66 min=5.71     ok  broadside compare   nodes= 66 min=5.05
  ok  ledger     gallery   nodes=320 min=5.13     ok  broadside gallery   nodes=320 min=5.05
  ok  ledger     access    nodes= 40 min=5.13     ok  broadside access    nodes= 40 min=5.60
FOCUS INDICATORS   min ring 5.13 (ledger) · 6.15 (broadside), threshold 3.0
OVERLAP            no text box sits on another
SCROLL             the wheel moves the page where there is more than a screen
LAYOUT / LEGIBILITY small_text=0 on all 64 screen/width combinations

all checks passed
```

This gate is the one CI fails the build on, so it is not allowed to be advisory.

### 3.2 `scripts/check_interactions.py` — the one red gate

78 browser checks. The ones it reaches pass except the console scroll lock, which is deliberate:
the console view is intentionally frozen while the stage animates, so "page scroll is released"
fails there by design. A full run also reports:

```
· console: the stage still scrolls with motion armed 0 → 0
· ledger / broadside: proportions preserved 1.00 vs 0.81   (artwork is contained, not stretched)
· ledger / broadside: the wordmark is set once, as type 0
· mobile: the brand band fits 390×102
```

The same failures appear on the base commit `02f7ff5`, and in this environment the script
additionally aborts part-way through the ledger pass on a click timeout — on the base commit as
well, so it is not a regression. `make verify` reports this gate as **FAIL** rather than dropping
it or loosening it.

## 4. Not verified here

| Check | Status |
|---|---|
| `docker build -t agentshield:submission .` | **NOT RUN here** — there is no Docker binary in the environment these checks ran in. CI does run `docker build -t agentshield:ci .` as a step, so the result is whatever that step reports; nothing in this document claims the image builds. |
| GitHub Actions | `.github/workflows/ci.yml` runs `pytest` on Python 3.11/3.12/3.13 for pushes to `main`. It has only ever seen the pushed commits; a commit that has never been pushed has no run. |
| A real model in the loop | the default planner is scripted. `--provider` paths are covered by unit tests against a stub server, not by a live provider key. |

## 5. The determinism claims, and where the numbers on screen come from

Two stamps are visible in the UI on purpose:

- **`seed 20261208`** — the corpus seed. Every scenario, every receipt and every number in
  `results.json` is generated from it, and `make data` reproduces the world bit for bit. Without
  the seed on screen the word "deterministic" would be unverifiable.
- **`build 2027.01.01.1`** — served by `/api/health`, read from `VERSION`. It answers one
  question: *is the page I am looking at the tree I extracted?* If the browser shows a different
  stamp, an older server is still running on the port or a cached shell is being served.

Both are one line of monospace in the honesty strip, and neither is decorative: they are the only
way to tell a stale build from a real defect.
