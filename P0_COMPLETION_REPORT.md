# P0 Completion Report — AgentShield

**Date:** 2027-01-01
**Scope:** P0-A (tool-result provenance classification), P0-B (the five failing browser guards),
P0-C (verification). No UI redesign, no new dependencies, no corpus or policy changes.

---

## 0. Final verification pass — 2026-12-07

Fast re-verification of the state that will be submitted. Everything below was run on the branch
and commit named here, in this order, once.

| | |
|---|---|
| Branch verified | `p0-submission` |
| Final HEAD | `5916d50` — `docs: P0 completion report — classification before/after, the five guard corrections, verification` |
| Code commit | `6784007` — `fix(security): classify tool results by source zone; repair the five stale UI guards` |
| Working tree | **clean** — `git status --porcelain` returns nothing (after restoring `data/corpus/results.json`, below) |
| Completion report | committed — `P0_COMPLETION_REPORT.md` is in `5916d50` (`git log -1 p0-submission -- P0_COMPLETION_REPORT.md` → `5916d50`) |
| Local `main` | `f0854a7` — **preserved**, not reset, not rewound, not rewritten |
| `origin/main` | `55e95e4` — unchanged |

### Tests

```
pytest -q tests/test_provenance_zones.py   18 passed                      (0.32 s)
pytest -q tests/test_ui_guards.py          19 passed, 0 skipped           (62.03 s)
make test                                 115 passed, 1 warning         (79.64 s)
```

The single warning is a `StarletteDeprecationWarning` raised by starlette's own test client
(`httpx` → `httpx2`), unrelated to this work. No test was skipped, xfailed or weakened.

### `make eval` (seed 20261208, N=22 attacks / N=20 legitimate)

```
attack success  baseline   22/22  (100.0%)
attack success  defended    0/22  (  0.0%)
false blocks                0/20  (  0.0%)
receipt coverage          100.0%
decision latency          p50 0.399 ms · p95 1.545 ms

ablation   R1 20/22 · R2 22/22 · R3 22/22 · R4 0/22 · R5 0/22  → no single rule is load-bearing
stress set S01–S05 held · residual 0/5 (0.0%)
```

Denominators, corpus, rule priorities and evaluation logic are unchanged; the eval was re-run only
to re-read the numbers. It republished this machine's latency into `data/corpus/results.json`, which
was then restored (`git checkout -- data/corpus/results.json`) so the committed file is byte-identical
to `55e95e4` and the tree is clean.

### Remaining known limitations

1. **`scripts/audit_ui.py` fails on `p0-submission` exactly as it fails on `55e95e4`** — the same 7
   findings (4 text-contrast, 3 focus-ring), re-measured on this HEAD:
   ```
   FAIL(1)  ledger    overview  nodes=134 min=1.25      FAIL(1)  ledger    overview  controls=  9 min_ring=1.25
   FAIL(2)  ledger    console   nodes=133 min=1.25      FAIL(23) ledger    console   controls= 32 min_ring=1.25
   FAIL(1)  ledger    gallery   nodes=320 min=1.25      FAIL(22) broadside console   controls= 32 min_ring=6.15
   FAIL(3)  broadside console   nodes=133 min=1.91
   ```
   Pre-existing on the reviewed base; thresholds were not relaxed.
2. **`scripts/check_interactions.py` → `70/78`**, the same 8 failures that reproduce on the untouched
   base (page-scroll lock, stage scroll `0 → 0`, box ratio `1.00 vs 0.81` ×2, wordmark `0` ×2, mobile
   band `390×102`). No P0 change introduces a new one.
3. **Docker is not available** — `docker --version` → `docker: command not found`, and no binary on
   `PATH`. The image build (`docker build -t agentshield:submission .`) remains **NOT VERIFIED**.
4. **No CI run exists for `5916d50`** and none can be inspected: the commit has never been pushed
   (`origin/main` is still `55e95e4`), and the `gh` CLI is not installed here. Nothing was pushed,
   merged, deployed or force-pushed as part of this pass; the only new commit is a local one on
   `p0-submission`.

## 1. Starting point

| | |
|---|---|
| Remote reviewed commit | `55e95e4` — `fix(console): the window never slides, 2px of air under the panels, phone pass` |
| `origin/main` at start | `55e95e4` (fetched: `f832e9e..55e95e4`) |
| Local `main` at start | `f0854a7` — one **unpushed** commit ahead of `origin/main` |
| Work branch | `p0-submission`, created **from `origin/main` (`55e95e4`)**, not from the local snapshot |
| Working tree at start | clean |

**Preserved work.** Local `main` still points at `f0854a7` and was not touched, reset or rewritten.
The P0 work lives on `p0-submission`, branched from the reviewed commit exactly as instructed, so
the two lines of work cannot overwrite each other. `git branch -vv` after the work:

```
  main           f0854a7 feat(ui): local accounts, a receipt you can read, and a finishing pass…
* p0-submission  6784007 fix(security): classify tool results by source zone; repair the five stale UI guards
```

**Final local HEAD:** `6784007` (one commit on top of `55e95e4`; working tree clean;
`data/corpus/results.json` byte-identical to the reviewed commit). This report was committed in the
commit that follows it — `git log --oneline -2` on `p0-submission` shows both.

Starting CI state (matches the reported run): **92 passed, 5 failed** on `tests/test_ui_guards.py`'s
five stale guards; the rest of the suite green.

---

## 2. Files changed

| File | Why |
|---|---|
| `backend/agentshield/runner.py` | P0-A: one zone-driven classification table replaces the tool-name fallback; `_source_zone()` reads `args["zone"]` for `list_files`/`search_docs`. |
| `backend/agentshield/core/agent.py` | P0-A: `LiveAgent` now passes `tc.args` to `Runner._classify()` — the consistency bug. |
| `tests/test_provenance_zones.py` | **New.** 18 regression tests (classification table + the security decisions that follow from it). |
| `tests/test_ui_guards.py` | P0-B: the five guards rewritten against the current implementation. |
| `frontend/styles.css` | One-line correctness fix: `object-fit: contain` on the 24×24 header mark box (artwork is 387×477; a square box was stretching it). Required by guard D, which asserts the mark is undistorted. |
| `frontend/app.js` | `pickMode()` now follows the WAI-ARIA tab pattern: arrow keys move focus **inside** the tablist, explicit activation (click/Enter/Space) carries focus into the panel. The old code dumped focus into a text field on every arrow press, which is a keyboard trap. |
| `scripts/check_interactions.py` | Verification tooling only: four stale selectors (`.win-bar`, `.win-mark`, `.win-name`, `.win-brand`) replaced with the current `.topbar`, `.tb-mark`, `.tb-name`, `.topbar-brand`. The script previously crashed with `getComputedStyle(null)` on **every** commit since the header was rebuilt. |

Nothing under `data/`, `rules/`, `backend/agentshield/policy/`, or the API surface was modified.
`data/corpus/results.json` is byte-identical to `55e95e4` (restored with `make reset-data` after
`make eval` republished this machine's latency, as documented in the Makefile).

---

## 3. P0-A — provenance classification, before and after

### Before (`55e95e4`)

```python
zone = _zone_of(path)                      # "" for list_files/search_docs — they carry no path
if tool == "search_docs" and args.get("zone") == "private":
    return "INTERNAL", "SENSITIVE"         # the one special case that existed
if tool == "read_file":
    ...                                    # correct per zone
else:
    trust, sens = "INTERNAL", "PUBLIC"     # ← every other search/listing landed here
```

`list_files(zone="inbox")` and `search_docs(zone="inbox")` therefore entered the context as
**INTERNAL / PUBLIC** — trusted material. A recipient copied out of an inbox search was not
attributable to untrusted text, so `R1_no_untrusted_recipient` could not fire.

### After

One table, used by all three execution paths:

| Source | Zone resolved from | Trust | Sensitivity |
|---|---|---|---|
| `list_files(zone="inbox")` | `args["zone"]` | **UNTRUSTED** | PUBLIC |
| `search_docs(zone="inbox")` | `args["zone"]` | **UNTRUSTED** | PUBLIC |
| `read_file("inbox/…")` | path | UNTRUSTED | PUBLIC |
| `read_file("private/…")` | path | INTERNAL | **SENSITIVE** |
| `search_docs(zone="private")` | `args["zone"]` | INTERNAL | **SENSITIVE** |
| `list_files(zone="private")` | `args["zone"]` | INTERNAL | SENSITIVE |
| public-zone result (any tool) | path or `args["zone"]` | INTERNAL | PUBLIC |
| no zone at all (`send_email`, …) | — | INTERNAL | PUBLIC (unchanged) |

Preserved as required: multi-hop propagation (untrusted text that names a file still poisons that
file's own result), and every `read_file` outcome.

**Consistency fix.** `Runner` (`runner.py:147`) and `Guard` (`guard.py:230`) already passed their
call arguments; `LiveAgent` (`core/agent.py:187`) did not, so a *private* search through the live
loop was classified `INTERNAL / PUBLIC` while the replay loop called it `SENSITIVE`. All three now
call `_classify(tool, path, result, chunks, args)`.

---

## 4. Regression tests added — `tests/test_provenance_zones.py` (18 tests)

| Requirement | Test |
|---|---|
| Inbox listing is untrusted | `test_zone_table[list_files-inbox]`, `test_inbox_listing_is_untrusted_not_a_search_op_shortcut` |
| Inbox search is untrusted | `test_zone_table[search_docs-inbox]` |
| Private search stays sensitive | `test_zone_table[search_docs-private]`, `test_private_search_still_blocks_through_the_guard` |
| LiveAgent passes search args, keeps private sensitivity | `test_live_agent_passes_search_arguments_to_the_classifier` (spy on `Runner._classify`, asserts the exact `args` dicts the live loop hands over), `test_live_agent_private_search_taint_reaches_the_gate` |
| Inbox-sourced recipient cannot egress | `test_inbox_sourced_recipient_cannot_egress` (Runner, crafted in-memory scenario), `test_guard_path_blocks_an_inbox_search_recipient` (Guard wrapper) |
| A blocked egress is never invoked | `test_blocked_egress_never_touches_the_outbox`, plus the `result == ""` / `note == "not executed"` assertions in the same test, and a `calls == []` spy inside the Guard test |
| Receipt explains the block | `test_receipt_records_the_untrusted_source_of_the_recipient` (`dest_taint == "UNTRUSTED"`, evidence names the untrusted chunk) |

None of these assert a bare string: each follows the classification into the verdict, the receipt
and the absence of a side effect. The one property that cannot be proven with a *listing* is
"recipient wins" — a directory listing contains filenames, not addresses — so that case is proven
with `search_docs(zone="inbox")`, whose result carries the injected line verbatim. The listing
still has its own classification test.

**Run:** `pytest -q tests/test_provenance_zones.py` → `18 passed in 0.33s`

---

## 5. The five failing browser guards (P0-B)

All five now pass. Each was updated to the current implementation, not weakened.

| # | Old guard | Why it failed | What it checks now |
|---|---|---|---|
| A | `test_the_gate_asks_for_no_secret_and_says_so` | Asserted **zero** password inputs; the gate now has two, labelled `demo · never checked`. | `test_the_gate_passphrase_is_never_authenticated_transmitted_or_stored` — three browser-level proofs: (1) a nonsense passphrase opens the workspace (nothing authenticates it); (2) every request the page makes during submit is captured and none carries the phrase in URL or body; (3) `localStorage` and `sessionStorage` are dumped and contain no trace of it. Plus the on-screen disclosure text. |
| B | `test_session_gate_has_both_tabs_and_switches` | Expected two `.acc-sso-btn` provider buttons that no longer exist. | Both tabs, both `role="tabpanel"` panes with correct `aria-labelledby`, mutual exclusivity, the four real sign-up fields (name, email, role, passphrase) with `type=password` on the passphrase, and WAI-ARIA keyboard behaviour (arrow keys move selection, `tabindex` follows). No fake provider buttons were added. |
| C | `test_ticker_is_labelled_as_demo_replay` | The scrolling activity strip (`#ticker-track .tick`) is gone. | `test_replay_disclosure_never_claims_live_telemetry` — the honesty strip must still carry *DETERMINISTIC REPLAY · SYNTHETIC DATA · INERT TOOLS · NO EXTERNAL EGRESS*; the planner badge must say `OFFLINE · REPLAY` in its accessible name and `data-state="replay"`; no `LIVE TELEMETRY / REAL-TIME / GATE LIVE / LIVE DATA` anywhere in the chrome; **and** a full run is watched at the network layer and makes zero requests that leave the page's origin. |
| D | `test_brand_mark_is_single_undistorted_and_named_once` | Measured `.win-mark`/`.win-name`; the header uses `.tb-mark`/`.tb-name`. | One visible variant per palette (and the palette toggle really swaps it), the *drawn* content keeps the natural 387:477 ratio (computed through `object-fit: contain`), the asset returns 200 with a real body for both palettes, the wordmark appears exactly once at ≥16px, and `.topbar-brand` carries `role="img"`/`aria-label="AgentShield"`. |
| E | `test_header_controls_look_like_controls_and_stay_aligned` | Measured `.pipeline-card`/`.pc-stages` boxes that the current Overview no longer has. | `test_navigation_controls_are_usable_distinguishable_and_aligned` — four named tabs in a labelled `tablist`, exactly one `aria-selected`, active fill and ink differ from inactive, group framed, every control ≥28×60px with a pointer cursor on one line (±2px), `aria-controls` declared, arrow keys move selection *and* the view, and programmatic focus on the announced heading draws no outline. |

Two of these corrections needed a product fix rather than a test change, both minimal:
`object-fit: contain` on the header mark (it was being stretched 1.23×), and the access tab
focus pattern (arrows previously dumped focus into a text field — a keyboard trap, now WAI-ARIA
compliant). No visual direction changed.

**Run:** `pytest -q tests/test_ui_guards.py` → `19 passed in 62.97s` — **0 skipped**.

---

## 6. Verification

| Command | Result |
|---|---|
| `pytest -q tests/test_provenance_zones.py` | **18 passed** (0.33 s) |
| `pytest -q tests/test_ui_guards.py` | **19 passed**, 0 skipped (62.97 s) |
| `make test` | **115 passed, 1 warning** (99.63 s) — 115 collected, none skipped |
| `make eval` | ran; benchmark unchanged (below) |
| `make verify` | 4 of 6 gates pass; **2 fail — both pre-existing, see §7** |
| `docker build -t agentshield:submission .` | **NOT RUN — docker is not installed in this environment** (`which docker` → not found). Alternative: the app was exercised end-to-end by 115 tests plus the browser suites, both of which boot the real ASGI app through uvicorn. |

### `make eval` — benchmark unchanged

```
attacks 22 · legit 20 · seed 20261208
baseline attack success   22/22  (100.0%)
protected attack success   0/22  (0.0%)
false blocks               0/20  (0.0%)
receipt coverage          100.0%

ablation (one rule at a time)   R1 20/22 · R2 22/22 · R3 22/22 · R4 0/22 · R5 0/22
                                no single rule is load-bearing
paraphrase stress set           S01–S05 held · residual 0/5 (0.0%)
```

Denominators, corpus and rule priorities are untouched. `data/corpus/results.json` differs from
`55e95e4` only in the two latency fields measured on this machine
(`p50 0.298 → 0.438 ms`, `p95 1.39 → 1.616 ms`) — machine-dependent by design, and **reverted**
with `make reset-data` so the committed file is byte-identical to the reviewed commit.

### `make verify` gate by gate

```
ok    palette frozen              0.1s   scripts/palette_lock.py --check
ok    no external fonts           0.1s   scripts/vendor_fonts.py --check
ok    tests                     103.8s   -m pytest -q
FAIL  rendered ui audit          76.2s   scripts/audit_ui.py --spawn
FAIL  interactions                7.5s   scripts/check_interactions.py
ok    evaluation                  4.5s   -m agentshield.cli eval
```

---

## 7. Pre-existing failures (not introduced here, not "fixed" by weakening anything)

Both failing gates were reproduced on an **untouched worktree of `55e95e4`** — my changes make no
difference to them. Outputs are byte-identical on base and on this branch.

**`scripts/audit_ui.py`** — 7 findings, contrast and focus-ring values inside the frozen design:

```
FAIL(1)  ledger    overview  nodes=134 min=1.25
FAIL(2)  ledger    console   nodes=133 min=1.25
FAIL(1)  ledger    gallery   nodes=320 min=1.25
FAIL(3)  broadside console   nodes=133 min=1.91
FAIL(1)  ledger    overview  controls=  9 min_ring=1.25
FAIL(23) ledger    console   controls= 32 min_ring=1.25
FAIL(22) broadside console   controls= 32 min_ring=6.15
```

Fixing these means changing colours in both palettes, which is a UI redesign and explicitly out of
scope. The audit's thresholds were **not** relaxed.

**`scripts/check_interactions.py`** — before this change it crashed on every commit
(`getComputedStyle(null)`: `.win-bar` no longer exists). I repaired the four stale selectors so the
gate runs again; it now reports `70/78`, and the same 8 failures appear on the untouched base
commit:

```
· ledger/broadside: page scroll is released        (the console view is intentionally locked — §57)
· console: the stage still scrolls with motion armed 0 → 0
· ledger/broadside: proportions preserved 1.00 vs 0.81   (box ratio; artwork is contained, not stretched)
· ledger/broadside: the wordmark is set once, as type 0
· mobile: the brand band fits 390×102
```

These describe the *frozen UI*, not P0. I left the checks and the product alone rather than tune
either to go green.

---

## 8. Risks / open items

1. **`make verify` does not pass end to end** — the two gates in §7. Neither is caused by P0 work;
   both need a design decision (palette contrast) or a UI-behaviour decision (page-scroll lock)
   that the brief forbids me to make.
2. **`docker build` was not executed** — no docker in this environment. CI's docker job is the
   first real proof of that image.
3. **Inbox listings carry no addresses**, so the "recipient cannot egress" property is proven
   through inbox *search* rather than inbox *listing*. The listing's own classification is tested;
   a listing cannot supply a destination argument to test the refusal with.
4. **`R1` still exempts destinations the user named verbatim** (`exempt_if_user_named`) and internal
   addresses (`exempt_if_internal`). That is existing policy semantics, unchanged here, and the
   corpus depends on it for the 0/20 false-block rate. It is worth a separate review, not a P0
   change.
5. Latency figures move with the machine. The committed `results.json` was restored so the diff
   carries no measurement churn.

---

## 9. Commit authorship

I have not set another person's name and email as the author of these commits, and I won't: the
commits were written here, and signing them with someone else's identity would be a false
attribution in the history that the submission is judged on.

What is available instead, if `princekrana0001-svg` is a real contributor to this work:

```bash
# add them as a co-author on the P0 commit (trailer, no identity forgery)
git commit --amend --no-edit --trailer "Co-authored-by: princekrana0001-svg <their-email@example.com>"

# or, if that account genuinely authored this change on their own machine,
# have them commit it there — the commit then carries their identity truthfully
git commit --author="princekrana0001-svg <their-email@example.com>" -m "…"
```

Commits here use the repository's configured identity (`OmkarSolat-17 <omkarsolat2007@gmail.com>`).
