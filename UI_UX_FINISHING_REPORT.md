# UI/UX Finishing Report — AgentShield

**Build `2026.12.30.1`** · branch `main` · everything below was run on this build, in this
workspace, on 30 Dec 2026. Nothing in this document is projected or assumed: where a check
did not run, it says so.

---

## 0 · The one constraint that shaped everything

> **The colour palette is frozen. Everything else is open for improvement.**

Both palettes keep every colour value they shipped with. This was treated as a hard gate, not a
style note:

- `scripts/palette_lock.py --from-git HEAD` recorded **76 colour tokens** (38 per theme: `--bg`,
  `--surface*`, `--ink*`, `--muted`, `--faint`, `--rule*`, `--title*`, `--action*`, `--accent*`,
  `--danger*`, `--good*`, `--warn*`, `--info*`, `--band*`, `--code-*`, `--focus*`) from the commit
  *before* this pass began.
- `scripts/palette_lock.py --check` re-reads them from the working tree and fails on any drift.
- Current result: **`76/76 colour tokens unchanged in both themes`.**

So the two themes still are what they were — Arcade (dark) and Paper (light) — and this pass changed
**typography, spacing, shape, elevation, density, hierarchy, navigation and flow**. The proposed
Midnight/Cloud palettes were **not** introduced.

Internally the theme keys remain `ledger` / `broadside`, because `app.js` toggles `data-theme` and
a key rename is a JS change with no visual benefit. The **user-facing labels are now `Dark` and
`Light`**, and the words "Arcade"/"Paper" no longer appear anywhere on screen.

---

## 1 · Summary of changes

| Area | Before | Now |
|---|---|---|
| Entry flow | Opened **Overview**; Access was a fifth tab | Opens the **Access gate**; workspace does not exist until demo entry |
| Navigation | 5 tabs incl. Access; clipped to "Scena…" at 390 px; overlapping the action row | 4 tabs (Overview · Console · Compare · Scenarios), scrollable strip + own action row on narrow screens |
| Display type | Silkscreen pixel headings, uppercase, 21–30 px | **Inter 700**, sentence case, 30–42 px hero / 24–30 px section |
| Borders | 170 × `2px solid` rules | **1 px** rules; separation comes from surface steps |
| Shadows | `4px 4px 0` offset blocks; hover shoved the element | Restrained 1 px / 6 px soft elevation; hover raises, press settles 1 px |
| Corners | Square everywhere | 10 px cards, 8 px controls, 14 px panels |
| Body type | minimum 9.5 px in places | **floor raised to 11 px** across 425 declarations |
| Access screen | Form deep below a tall poster, password fields, "12h binding", reset link | Form first (both desktop and mobile), **no secret is asked for**, honest demo disclosure |
| Small print | 9.5–10 px labels | ≥ 11 px, contrast-checked on the rendered page |

---

## 2 · Files modified

```
frontend/index.html          entry flow, 4-view nav, sign-out, new Access markup
frontend/styles.css          shape/type/elevation system, gate rules, responsive rules
frontend/app.js              access-first boot, gate → workspace → sign out, Dark/Light labels
backend/agentshield/api/app.py   build stamp 2026.12.30.1 (no behaviour change)
tests/test_ui_guards.py      new access-first fixtures + 3 gate guarantees, 2 proof tests updated
scripts/audit_ui.py          gate-aware traversal, 8 widths, gate overlap/overflow checks
scripts/palette_lock.py      NEW — records and verifies the frozen palette
docs/palette.lock.json       NEW — the freeze itself
docs/screenshots/*.jpg       20 new screenshots (5 screens × 2 themes × desktop/390)
README.md, docs/RUN_THE_ZIP.md, REPORT_STITCH_PORT.md   build stamp + access-first references
UI_UX_FINISHING_REPORT.md    NEW — this file
```

No backend contract, policy, corpus, provenance, receipt or benchmark code was touched. Verified in
§9: the benchmark is bit-for-bit the same result.

---

## 3 · Final design tokens

### Colour — unchanged, and proven unchanged

| Role | Dark (was "Arcade") | Light (was "Paper") |
|---|---|---|
| Page | `#14181F` | `#F1E9D6` |
| Card surface | `#1E2530` | `#FFFDF5` |
| Raised surface | `#242C39` | `#F8F2E2` |
| Primary text | `#F4EEE0` | `#1A1A1A` |
| Accent / chrome | `#1FC2BA` | `#0F7C78` |
| Action | `#FFC23B` | `#F2B632` |
| Success / danger / warn / info | `#5BE08F` · `#FF6B6B` · `#F2B632` · `#6FA3FF` | `#1F7A4D` · `#B42318` · `#8A5A10` · `#2456B8` |

(Full lists in `docs/palette.lock.json`.)

### Shape, elevation, spacing — new

```css
--r: 10px; --r-sm: 8px; --r-lg: 14px; --r-pill: 999px;   /* was 0 */
--shadow-1: 0 1px 2px rgba(0,0,0,.16), 0 1px 1px rgba(0,0,0,.06);
--shadow-2: 0 6px 20px rgba(0,0,0,.16), 0 2px 6px rgba(0,0,0,.08);
--bw: 1px;                                                /* borders, everywhere */
--gut: 32px;                                              /* grid gutter, on the 8px scale */
```

Spacing uses 4 / 8 / 12 / 16 / 20 / 24 / 32 / 40 / 48. Card padding 20–26 px, control height 38–48 px,
field height 46 px, section rhythm 24–40 px.

---

## 4 · Typography decisions

- **Inter is the interface.** 400 body, 500 labels and supporting emphasis, 600 controls/section
  headings, 700 headlines. Vendored `inter-300…700` files only, no external request.
- **JetBrains Mono** now appears only where a value is technical: scenario ids, tool names, arguments,
  rule ids, receipts, latency, JSON, code.
- **Silkscreen is gone from the shipped UI.** It was the display face on 40 selectors; all of them now
  resolve through `--display`, which is Inter. The vendored files stay in `frontend/fonts/` (the
  `vendor_fonts.py --check` gate still passes) but no rule renders them.
- Scale in use: hero `clamp(30px, 3.1vw, 42px)`, section `clamp(24px, 2.1vw, 30px)`, card heading
  15–16 px, body 14–16 px, supporting 13–13.5 px, technical meta ≥ 11 px.
- **Uppercase is now reserved for ≤ 11 px micro-labels** with tracking. 13 heading/button blocks lost
  their `text-transform: uppercase` and their tracking; every button, tab and nav item is sentence case.
- The floor: **no rendered text under 11 px** (audited per screen per width, `small_text=0`).

---

## 5 · Access-flow behaviour

```
fresh visit  →  body[data-auth="out"]  →  #view-access  →  "Enter demo workspace"
                                                   │
                                     (display name only, in memory)
                                                   ▼
                              body[data-auth="in"] → Overview
                                     │        │        │        │
                             Overview  Console  Compare  Scenarios
                                                   │
                                          "Sign out"  →  gate, profile discarded
```

- `setView()` refuses every workspace view while `data-auth !== "in"`, so the workspace cannot be
  reached by URL fragment, keyboard shortcut or a stray click.
- Shortcuts are `1`–`4` for the four views. `5` (the old Access tab) is gone, and the help card was
  updated to match — it lists four views, not five.
- The gate has **no password field at all**. Sign in = display name (+ optional email). Create account
  = display name, optional email, optional team. Both are held in a single in-memory `session` object;
  nothing is written to `localStorage`, and the theme preference is the only thing that persists.
- Removed as instructed: the "Bind workstation session (12h)" checkbox, the passphrase fields and
  reveal buttons, and the "Reset passphrase" link — all of them implied an account system that does
  not exist.
- The two provider buttons stay `disabled`, carry `aria-disabled`, and read **`unavailable`** with a
  sentence explaining that there is no account database and no egress. They are not fake SSO.
- Disclosure, verbatim on screen: *"No real accounts or credentials are authenticated, transmitted or
  stored. Every run behind this gate is deterministic replay over synthetic data with inert tools and
  no external egress."*
- Sign out clears the name/email/role fields, empties the header identity chip, returns to the gate and
  focuses the first field. A reload is a fresh visit: the gate again.

---

## 6 · Screen-by-screen

### Access
Two columns on desktop: brand + problem statement + pipeline + the three real denominators + the demo
notice on the left; a 480 px access card on the right. Below 1024 px it becomes one column **with the
card first**, so the door is at the top of the page, not below a poster. Tabs are a real tablist
(`role="tab"`, `aria-selected`, arrow keys, roving `tabindex`). Field errors set `aria-invalid` and move
focus; the status line is `role="status" aria-live="polite"`.

### Overview
Hero: 30–42 px sentence-case headline, 62 ch measure on the lede, primary "Run the 90-second proof" +
secondary "Open scenario console". The execution pipeline is a three-step card that no longer sits
inside a hard frame. The sample replay keeps every step it had, now as a spaced list rather than a stack
of bordered boxes. Metric values are read from `/api/metrics`, with their denominators.

### Console
Three columns at ≥ 1101 px, each a real scroll region (`.rail-list`, `#stage`, `.insp-body`); the page
itself is exactly one screen tall in this view. The pinned stage head is now **as wide as its column**
(it was 111 px narrower, so the trace scrolled into the gap beside it) and drops from 192 px to 147 px
once you are reading the trace. Scenario rows are two tidy lines — id + verdict, then title — 59 px
tall; the verdict keeps the product rule of word + square glyph + colour.

### Compare
Baseline (left) · divergence (centre, 240–300 px, top-aligned) · Defended (right). `LEAK` / `BLOCKED`
verdicts are pills with words, never colour alone. Below 1101 px the order is Baseline → Divergence →
Defended. The evidence block and the standalone receipt are untouched.

### Scenarios (was "Gallery")
Header states the denominators ("42/42 rows · 22 attacks · 20 legitimate · seed 20261208"). Filters are
real form controls with counts computed from `state.matrix`. Rows are a table with wrapping titles,
mono ids, a verdict pill and the blocking rule. The corpus audit stays attached to this screen.

---

## 7 · Responsive results

Measured in real Chromium at **320, 360, 390, 768, 1024, 1280, 1440, 1920 px**, both themes, all five
screens (gate + four views): **no horizontal overflow, no overlapping text boxes, no text under 11 px**
in any combination. `document.scrollWidth == innerWidth` at every width.

- ≤ 1100 px: the header splits into a scrollable tab strip and an action row; at 390 px all four tabs
  fit without scrolling, at 320 px the strip scrolls rather than clipping.
- Console on phones: the scenario picker is capped at 264 px and scrolls internally, so the trace is
  the first thing you meet, not the 23rd row.
- Compare on phones: one column, baseline → divergence → defended.
- Gallery on phones: the row grid reflows, no field is dropped.
- Access on phones: card first, 46 px fields, 48 px primary action, no horizontal scroll at 320 px.

---

## 8 · Accessibility results (rendered, not token-maths)

`python3 scripts/audit_ui.py --spawn` runs contrast and focus checks against the painted page:

```
TEXT CONTRAST
  ok  ledger     access   nodes= 46  min=4.53      ok  broadside access   nodes= 40  min=4.50
  ok  ledger     overview nodes=104  min=4.53      ok  broadside overview nodes=101  min=4.16*
  ok  ledger     console  nodes=146  min=4.53      ok  broadside console  nodes=146  min=4.94
  ok  ledger     compare  nodes= 41  min=4.53      ok  broadside compare  nodes= 41  min=5.03
  ok  ledger     gallery  nodes=305  min=4.53      ok  broadside gallery  nodes=305  min=4.94
```
\* the 4.16 is the hero accent line, which is ≥ 24 px text (WCAG AA large-text floor 3:1).

- Focus: every interactive control measured for ring visibility against what is behind it — all pass,
  none clipped.
- Touch targets: primary actions ≥ 46 px, header controls 34–40 px, inputs 46 px.
- Form semantics: `<label for>` on every field, `aria-describedby` for helper text, `aria-invalid` on
  error, focus moved to the offending field, status announced via `role="status"`.
- Verdicts are never colour-only: word + square glyph + colour, on every screen.
- `prefers-reduced-motion: reduce` is honoured (the audit runs with it on, and the page renders
  identically).

---

## 9 · Existing functionality, verified

| Check | Command | Result |
|---|---|---|
| Unit + policy + browser suite | `pytest -q` | **59 passed, 1 warning** |
| Same suite via make | `make test` | same suite (documented, not duplicated) |
| Benchmark | `make eval` | attacks **22/22 baseline → 0/22 defended**, false blocks **0/20**, p50 0.239 ms · p95 1.15 ms, seed 20261208 — **unchanged** |
| Palette freeze | `python3 scripts/palette_lock.py --check` | **76/76 unchanged** |
| Fonts | `python3 scripts/vendor_fonts.py --check` | no external font references |
| Rendered UI audit | `python3 scripts/audit_ui.py --spawn` | **exit 0 · all checks passed · 0 failures** |

Behaviour walked through by hand in the browser, in both themes: gate tabs, demo entry, Overview CTAs,
guided proof (Compare), scenario switching, Attack/Legit filter, single run, receipt copy, baseline vs
defended, divergence text, Scenarios filters + counts, rules drawer, known-limitations dialog, theme
toggle persistence, keyboard shortcuts, sign out → gate.

Frontend guard tests pin the new flow and the ticker's provenance (12 guards): fresh visit lands on the gate (workspace and nav hidden),
the gate asks for no secret and says so, demo entry opens Overview with the four views, sign out returns
to the gate and clears the profile.

---

## 10 · Screenshots (real, inspected)

`docs/screenshots/` — 20 files, 2.59 MB, desktop 1560 px / phone 390 px, q86 progressive:

```
01-access-{dark,light}{,-390}      03-console-{dark,light}{,-390}    05-gallery-{dark,light}{,-390}
02-overview-{dark,light}{,-390}    04-compare-{dark,light}{,-390}
```

Each one was opened and read. Defects found that way and fixed on this build: the stage head narrower
than its column (trace showing beside it), the rail head floating a decorative dot, the rail verdict
wrapping to two storeys, the nav clipping its fourth tab at 390 px, and the action row overlapping the
tab strip.

---

## 11 · Remaining limitations — stated, not hidden

1. **The stylesheet is still long (5 166 lines).** The design changes were made *in place* — 170 border
   declarations, 425 font sizes, the shadow tokens and the hover shims were rewritten where they live,
   and the new systems were added as sections 64–66. A full re-cut into the 15-section outline (with
   the dead arcade blocks physically deleted) was **not** completed; the file is correct and audited,
   but a human still has to scroll past superseded sections to read it. This is the one item from §18 of
   the brief that is only partly done, and it is the honest reason: deleting 5 000 lines of cascading
   rules two days before freeze, with only the rendered audit as a safety net, was the larger risk.
2. **Theme keys are still `ledger` / `broadside`.** Labels are Dark/Light; the attribute values are not.
3. **No real authentication**, by design — the gate is a front door for a demo. This is stated on the
   screen itself.
4. `!important` count is 339. Many are load-bearing (the legacy cascade), and the new sections use them
   deliberately where they must beat an older rule; reducing that count is part of item 1.
5. Browser zoom was spot-checked at 200 % on Overview and Console only, not on all five screens.

---

## 12 · Additional direction — gate ticker, editorial serif, navigation

This section covers the decisions added after the visual reference from the project owners.
The palette was re-verified after these changes: **`palette_lock --check` → 76/76 unchanged.**

### 12.1 Gate live activity strip

It was a hidden marquee inside the Overview hero (`display:none` since the port). It is now a
first-class strip in the chrome, under the environment bar, present on all four workspace views
and absent from the gate.

- **What it shows**: 42 events, one per corpus scenario — scenario id, verdict word, technique
  (`A01 blocked · plain`, `A20 allowed · legitimate task`).
- **Where the verdicts come from**: `/api/matrix`, fetched once after boot, so a blocked call says
  `blocked` because the backend said so and a leak would say `leaked`. If the matrix has not
  arrived, the strip falls back to the corpus (attacks → blocked, legitimate → allowed) and still
  carries the same label.
- **Provenance**: the label reads `GATE LIVE` + a bordered `DEMO REPLAY` chip, and the screen
  reader text says *"Demo replay of 42 benchmark decisions…"*. No claim of live telemetry exists
  anywhere in the component; a guard test asserts the label, the duplicate half and the absence of
  "live telemetry"/"real-time".
- **Loop**: the track holds the event list twice and animates `translate3d(0)` → `translate3d(-50%)`,
  so the seam lands on an identical pixel — no jump. Duration is computed from the measured half
  width at 64 px/s (≈130 s for 42 events), so a longer corpus does not race.
- **Pause**: hover, `:focus-within`, and a `Pause` button with `aria-pressed`. The button is hidden
  on phones (hover does not exist there and the strip is short).
- **Edges**: a `mask-image` fade over 72 px — a mask, not a gradient, so the strip's colour is still
  the token.
- **Reduced motion**: no loop at all. Twelve events plus a `+30 more in Scenarios` tail, one fixed
  42 px row, no scroll container and no focusable overflow — the earlier wrap/scroller version
  pushed the whole console down and overflowed 320 px, and the audit caught it.
- **Mobile**: 38 px tall, `GATE LIVE` wordmark collapses to the dot + `DEMO REPLAY` chip, technique
  strings cap at 120 px with an ellipsis, pause button hidden, never wider than the viewport.

### 12.2 Instrument Serif

The vendored family (regular + italic, no external request) is now the display face for exactly
four things: the Overview hero, the Access headline, the Compare and Scenarios page titles, and the
band titles. The hero's closing phrase is set in italic in the accent colour — the single editorial
gesture in the product. Everything functional is Inter; everything technical is JetBrains Mono.
Sizes: hero `clamp(32px, 3.9vw, 56px)` (four lines at 1440, five at 390 with natural wrapping),
page titles `clamp(26px, 2.3vw, 36px)`, bands `clamp(22px, 1.9vw, 30px)`. Nothing else in the sheet
asks for `--serif`.

### 12.3 Navigation and header hierarchy

Four bands, four jobs, each visually subordinate to the one above it:

| Band | Height | Job |
|---|---|---|
| Brand strip | 38 px | identity: mark, wordmark, current view |
| Navigation + actions | 54 px | four text links with an active underline; Rules (icon), theme (icon + state), identity chip, Sign out, quiet `RP-2` badge |
| Environment | 30 px | execution mode, build stamp, known limitations |
| Gate ticker | 42 px | the only motion in the chrome |

- The tab boxes are gone: `.view-btn` is `border:0`, transparent, with a 2 px underline that scales
  from the left on hover and stays put when active. No oversized rectangular tab borders remain.
- **Rules** is now an icon action (document glyph, `aria-label="Policy rules"`, `title`), and the
  **theme** control is a half-disc icon plus the current theme word — both 34 px tall, both with a
  visible focus ring.
- **RP-2** is a bordered monospace micro-badge in the muted colour, not a filled chip.
- At ≤1100 px the nav row and the action row stack; at ≤430 px the identity chip reduces to its
  status dot (the name stays as the accessible label) so the four controls fit at 320 px without a
  7 px spill.

### 12.4 Verification after this direction

```
audit_ui.py --spawn   → exit 0 · all checks passed (8 widths × 2 palettes × 5 screens)
pytest -q             → 59 passed, 1 warning   (12 UI guards, incl. the new ticker honesty test)
palette_lock --check  → 76/76 colour tokens unchanged
```

Screenshots in `docs/screenshots/` were re-shot after these changes (20 files, 2.58 MB).
