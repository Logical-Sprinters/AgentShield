# AgentShield — pixel reskin (Paper · Arcade)

**Date:** 29 Dec 2026, finished ~19:10 IST — inside the 20:00 fallback window, so **the full reskin shipped, not the fallback.**
**Commits:** `7e08f6b` (reskin) · `0ba952e` (exact palette + panels under coloured text)
**Scope:** presentation only. No backend, policy, tool, corpus or benchmark file was touched.

---

## 1. Summary

The console has been reskinned into a pixel/terminal system without rebuilding it. Silkscreen
(SIL OFL 1.1, vendored into `frontend/fonts/`) now sets the wordmark, window title bars, tabs,
buttons and section headings at 16 px and above; Inter and JetBrains Mono keep body copy,
evidence, receipts and tables exactly as they were. Every corner is square, every panel and
button carries a 2 px rule and a 4 px hard offset shadow, each main panel has a teal title bar
with three square window buttons, tabs are chunky raised keys with the active one inverted, and
verdicts are square bordered chips that always spell the word (`BLOCKED`, `ALLOWED`, `LEAKED`).
The receipt and the trace log stay on a dark plate with mono type. Palette is applied as
specified — Paper `#F1E9D6/#FFFDF5/#1A1A1A`, Arcade `#14181F/#1E2530/#F2EBD9`, teal chrome,
amber action, blue for links and selection only, red only for blocked or leaked, green only for
allowed. All four gates are green: 54 tests, 22/22 → 0/22 with 0/20 false blocks, the rendered
contrast/focus audit exits 0, and no external font reference exists.

---

## 2. Changes, by file

### 2.1 `frontend/styles.css` (607 lines changed)

**Token block replaced** (the two theme blocks at the top of the sheet; the theme *keys* stay
`ledger`/`broadside` because `app.js` toggles `data-theme` and no JavaScript may change).

| Token | Arcade (ledger) | Paper (broadside) |
|---|---|---|
| `--bg` | `#14181F` | `#F1E9D6` |
| `--bg-2` | `#191E27` | `#EADFC6` |
| `--surface` | `#1E2530` | `#FFFDF5` |
| `--surface-2` | `#242C39` | `#F8F2E2` |
| `--ink` | `#F2EBD9` | `#1A1A1A` |
| `--rule` / `--rule-strong` | `#F2EBD9` | `#1A1A1A` |
| `--title` / `--title-ink` | `#1FB5AE` / `#0E1116` | `#0F7C78` / `#FFFFFF` |
| `--action` / `--action-ink` | `#F2B632` / `#0E1116` | `#F2B632` / `#1A1A1A` |
| `--info` | `#6FA3FF` | `#2456B8` |
| `--block` (`--danger`) | `#FF6B6B` | `#B42318` |
| `--allow` (`--good`) | `#5BE08F` | `#1F7A4D` |
| `--muted` / `--faint` | `#B3AC9C` / `#9C9686` | `#55534A` / `#63614F` |
| `--code-bg` / `--code-fg` | `#0B0E13` / `#F2EBD9` | `#0E1116` / `#F2EBD9` |
| `--shadow-hard` | `4px 4px 0 var(--rule)` | same |
| `--dither-img` | 4×4 dither, ink 5 % | 4×4 dither, ink 6 % |
| `--r`, `--r-lg` | `0px` | `0px` |

Two secondary tokens sit below the specified values and are documented as deliberate:
`--accent` in Paper is `#0D716D` (specified `--title` `#0F7C78` is 4.16:1 as *small text* on
cream but 5.03:1 under white, so it stays the bar colour and the accent steps one notch darker);
`--faint` in Paper is `#63614F` so 11 px labels clear 4.5:1 on `--bg-2`. Everything else is the
specification's value exactly, including `--allow #1F7A4D`.

**Nineteen appended passes** (the sheet keeps its original rules; these arrive last and win on order):

| § | Selectors |
|---|---|
| 1 grid | `*, *::before, *::after` (`border-radius: 0`, `box-sizing: border-box`), `body` (dither background) |
| 2 window chrome | `.win-bar`, `.win-title`, `.win-dots`, `.win-dots i`; `.rail-head`, `.stage-head`, `.insp-head`, `.audit-head`, `.cmp-top`, `.gal-top`, `.drawer-head`, `.cmp-head` + their `::after` window buttons and `h1/h2/h3` |
| 3 tabs | `.views`, `.view-btn`, `.view-btn:hover`, `.view-btn.is-on`, `.view-btn.is-on::after` |
| 4 buttons | `.cta`, `.run-btn`, `.cmp-run`, `.cta-2`, `.cta-ghost`, `.compare-btn`, `.seg-btn`, their `:hover`/`:active`, `.cta-arrow`, `.switch`, `.switch .knob`, `.switch.is-on` |
| 5 badges | `.badge`, `.badge.allow`, `.badge.block`, `.badge.flag/.signal` |
| 6 panels | `.rail`, `.stage`, `#inspector`, `#audit`, `.gal-card`, `.keys-card`, `.drawer-panel`, `.band`, `.pillar-box`, `.outcome`, `.cmp-col`, `.stat`, `.trace-panel`; `.honesty-bar`, `.topbar`, `.wordmark` |
| 7 evidence dark | `#inspector`, `.trace`, `#cmp-evidence` (local token re-map to the dark plate), their `:focus-visible` |
| 8 no gradients | `.ticker`, `.trace-wrap`, `.diff-note`, `.cmp-ev-grid`, `.step.is-sel .step-head` |
| 9 focus | `:focus-visible`, plus `.view-btn/.cta/.run-btn/.cmp-run/.seg-btn/.cta-2/.cta-ghost/.compare-btn:focus-visible` |
| 10 reduced motion | `@media (prefers-reduced-motion: reduce)` |
| 11 labels | title-bar descendants, `.task-tag`, `.rail-head .seg`, `.seg-btn`, `.compare-strip`, `.cmp b` |
| 12 display type | `.lh-title`, `.gal-title`, `.outcome-title`, `.cmp-verdict`, `.band-title`, `.drawer-head h3`, `.keys-card h3`, `.pillar h3`, `.sec-h`, `.shell` |
| 13 colour law | `.outcome[data-kind="BLOCKED"/"CLEAN"/"LEAK"]` + `::before` + `.outcome-title`, `.cmp-col[data-out]` `.cmp-verdict`, `.gal-card .p-val b`, `.gal-card.is-legit .p-val b`, `.p-val s`, `a`, `::selection`, `.band-head`, `.band-steps li` |
| 14 bars/ink | `:is(.rail-head, .stage-head, .insp-head, .audit-head, .cmp-top, .gal-top, .drawer-head, .cmp-head) :is(h1…code)`, the same for `:focus-visible`, `.copy-btn`, `.cmp-run`, `.gal-grid`, `.gal-card` |
| 15 column heads | `.cmp-col .cmp-head`, `.cmp-col:not(.is-settled) .cmp-head`, its `*`, `:is(strong, u, s, ins, td, th, time, mark, kbd)` inside bars |
| 16 verdict chips | `.cmp-col[data-out] .cmp-verdict` (idle ink chip, red chip for LEAK/BLOCKED, green for CLEAN), `.cmp-kicker`, `.cmp-sub` |
| 17 clearance | the same eight bars, `padding-right: 70px !important` |
| 18 legend | `.dot`, `.dot.leak/.blocked`, `.dot.clean`, `.gal-legend` |
| 19 panels under colour | `.lh-stats`, `.lh-stats > *`, `.proof`, `.proof-item`, `.ticker` |
| 20 narrow screens | `@media (max-width: 620px)`: `.stage-head`, `.stage-head .task-line`, `.task-text`, `.compare-strip`, `.cmp-top`, `.gal-top`, `.win-title` — the window bars stack instead of squeezing the task text to one word per line |

### 2.2 `frontend/index.html` (+7 lines)

One block added, immediately inside `<div class="app">`:

```html
<!-- PIXEL :: page window chrome. Decorative: the wordmark and the pane titles
     below carry the same names for assistive tech. -->
<div class="win-bar" aria-hidden="true">
  <span class="win-title">AgentShield // enforcement console</span>
  <span class="win-dots"><i></i><i></i><i></i></span>
</div>
```

No existing element, ID, class or text node was moved, renamed or removed. Every other title bar
is painted onto a head element that already existed (`.rail-head`, `.stage-head`, `.insp-head`,
`.audit-head`, `.cmp-top`, `.gal-top`, `.cmp-head`, `.drawer-head`), which is why the markup diff
is seven lines.

### 2.3 `scripts/vendor_fonts.py` (+1 family)

`FAMILIES` gains `"Silkscreen:wght@400;700"`. Regenerating wrote `silkscreen-400-latin.woff2`
(3.5 KB) and `silkscreen-700-latin.woff2` (3.2 KB) and appended both `@font-face` blocks to
`frontend/fonts/fonts.css` with `font-display: swap`.

### 2.4 `frontend/fonts/LICENSE-silkscreen.txt` (new, 93 lines)

The complete SIL Open Font License 1.1 text, fetched from the Google Fonts repository copy of the
Silkscreen project. First line: *Copyright 2001 The Silkscreen Project Authors
(https://github.com/googlefonts/silkscreen)*.

### 2.5 `tests/test_ui_guards.py` (+15/−6)

Five assertions became case-insensitive (`#btn-cmp-run .run-txt`, `#cta-console`, `#cmp-v-on`,
`#cmp-v-off` ×2). Nothing behavioural changed: the buttons now render uppercase through CSS, and
Playwright's `inner_text` returns rendered text. No test was deleted, weakened or added.

### 2.6 `docs/screenshots/` (16 files)

See §4.

---

## 3. Gates — full command output

```
$ make test
54 passed, 1 warning in 123.98s (0:02:03)

$ make eval
AgentShield evaluation  (seed 20261208)

  attacks                 22
  legitimate tasks        20

  attack success  baseline 22/22  (100.0%)
  attack success  defended 0/22  (0.0%)
  false blocks             0/20  (0.0%)
  decision latency         p50 0.315 ms · p95 1.41 ms
  receipt coverage         100.0%

$ python3 scripts/audit_ui.py --spawn
40 checks ok
all checks passed
exit=0

$ python3 scripts/vendor_fonts.py --check
no external font references
```

The audit's full output, verbatim:

```

TEXT CONTRAST (rendered, per screen per palette)
  ok       ledger    overview  nodes=363 min=4.76
  ok       ledger    console   nodes=115 min=5.23
  ok       ledger    compare   nodes= 40 min=5.23
  ok       ledger    gallery   nodes=270 min=5.23
  ok       broadside overview  nodes=363 min=4.55
  ok       broadside console   nodes=115 min=5.03
  ok       broadside compare   nodes= 40 min=5.03
  ok       broadside gallery   nodes=176 min=5.03

FOCUS INDICATORS
  ok       ledger    overview  controls=  7 min_ring=11.82
  ok       ledger    console   controls= 31 min_ring=7.46
  ok       ledger    compare   controls=  6 min_ring=7.46
  ok       ledger    gallery   controls= 45 min_ring=11.82
  ok       broadside overview  controls=  7 min_ring=14.39
  ok       broadside console   controls= 31 min_ring=5.03
  ok       broadside compare   controls=  6 min_ring=5.03
  ok       broadside gallery   controls= 45 min_ring=14.39

LAYOUT / LEGIBILITY
    320px overview  ok        small_text=0
    320px console   ok        small_text=0
    320px compare   ok        small_text=0
    320px gallery   ok        small_text=0
    390px overview  ok        small_text=0
    390px console   ok        small_text=0
    390px compare   ok        small_text=0
    390px gallery   ok        small_text=0
    768px overview  ok        small_text=0
    768px console   ok        small_text=0
    768px compare   ok        small_text=0
    768px gallery   ok        small_text=0
   1024px overview  ok        small_text=0
   1024px console   ok        small_text=0
   1024px compare   ok        small_text=0
   1024px gallery   ok        small_text=0
   1280px overview  ok        small_text=0
   1280px console   ok        small_text=0
   1280px compare   ok        small_text=0
   1280px gallery   ok        small_text=0
   1440px overview  ok        small_text=0
   1440px console   ok        small_text=0
   1440px compare   ok        small_text=0
   1440px gallery   ok        small_text=0

all checks passed
```

Gates were run after the last CSS change (`b8adf6c`), not before it.

---

## 4. Screenshots

All sixteen were taken on the shipped build, from a server started on port 8000, with each view
driven into a real state (Console: A01 run with the gate on and its BLOCK step opened; Compare:
`Run both` completed with the evidence panel visible; Gallery: fully populated). None failed.

| View | Arcade (dark) | Paper (light) |
|---|---|---|
| Overview | `01-overview-ledger.jpg` · `01-overview-ledger-390.jpg` | `02-overview-broadside.jpg` · `02-overview-broadside-390.jpg` |
| Console | `06-console-ledger.jpg` · `06-console-ledger-390.jpg` | `03-console-broadside.jpg` · `03-console-broadside-390.jpg` |
| Compare | `04-compare-ledger.jpg` · `04-compare-ledger-390.jpg` | `04-compare-broadside.jpg` · `04-compare-broadside-390.jpg` |
| Gallery | `05-gallery-ledger.jpg` · `05-gallery-ledger-390.jpg` | `07-gallery-broadside.jpg` · `07-gallery-broadside-390.jpg` |

Existing names are kept (`01`, `02`, `04-compare-ledger`, `05`, `06`, `07`) so the README's image
links still resolve; `03-console-broadside` and `04-compare-broadside` are restored because the
README pairs both palettes; every 390 px shot carries the `-390` suffix. All sixteen pass the
audit, so the old files were replaced rather than kept alongside.

---

## 5. Preserved behaviour — verified

| Item | Status | Evidence |
|---|---|---|
| Guided proof (CTA → Compare → A01 → divergence) | **verified** | manual run: click `#cta-console` lands on `DIVERGENCE AT STEP 04`, evidence panel visible, CTA re-enabled; also `test_guided_proof_from_a_clean_load` and `test_guided_proof_is_idempotent` |
| Duplicate-run guard | **verified** | `test_duplicate_trigger_runs_once` — exactly 2 `/api/run` fetches; `.is-on` state and `state.running` untouched |
| Timer cleanup | **verified** | `test_no_timer_leak` — `window.__asDebug.timers() === 0` after settle |
| Failure handling | **verified** | `test_failure_is_visible_and_controls_are_restored` — `#cmp-error` shown, columns reset, button restored |
| Receipt auto-open (first defended BLOCK) | **verified** | `test_guided_proof_*` + manual: `#cmp-evidence` shows `R1_no_untrusted_recipient`; Console inspector shows receipt `R-…-04` |
| Divergence text | **verified** | `#cmp-diff` reads "DIVERGENCE AT STEP 04 … the same tool, the same arguments and the same verdict … only the decision differs" |
| Honesty bar text | **verified** | `inner_text('.honesty-bar')` contains `DETERMINISTIC REPLAY · SYNTHETIC DATA · INERT TOOLS · NO EXTERNAL EGRESS` |
| LIVE only when live | **verified** | clicking `#btn-planner` leaves the bar without the word `LIVE` (no live run has returned) |
| Rules drawer | **verified** | `role="dialog"`, `aria-modal="true"`, focus inside on open, Escape closes, focus returns to `#btn-rules` |
| IDs and classes `app.js` queries | **verified** | no ID or class removed; the only markup addition is `aria-hidden` chrome |

No JavaScript was modified in this reskin except the five test assertions above (which live in
`tests/`, not `frontend/`). `frontend/app.js` is byte-identical to `HEAD~2`.

---

## 6. Licence

Silkscreen — **SIL Open Font License 1.1**. Copyright 2001 The Silkscreen Project Authors
(https://github.com/googlefonts/silkscreen). Full text stored at
`frontend/fonts/LICENSE-silkscreen.txt`; both woff2 files live beside it and are served from the
app itself. The other families (Inter, Instrument Serif, JetBrains Mono) were already vendored
and keep their licences; nothing is fetched from a CDN at runtime, and
`scripts/vendor_fonts.py --check` fails the build if a CDN reference ever returns.

---

## 7. TODOs

- `TODO(font)` — **not used.** Silkscreen downloaded, vendored and licensed; the fallback was not needed.
- `TODO(cross-browser)` — Chromium only in this environment. Firefox and Safari were not tested;
  Silkscreen, `color-mix()` (two places, both in the dark-panel token map) and `:is()` all need a
  modern engine.
- `TODO(screenshots-2x)` — the 390 px shots are captured at 3× DPR and downscaled to 390 CSS px;
  the desktop shots are 1560 px wide. Neither is a print asset.

---

## 8. Risk — what could look wrong on a projector

1. **Halation on a bright projector.** Paper is a cream field with near-black rules; at high
   brightness the 2 px rules can bloom slightly. Arcade is the safer demo theme in a lit room,
   Paper the safer one in a dark room. Both are audited at 4.5:1, so the words stay readable either way.
2. **Silkscreen is wide.** Tabs and buttons take noticeably more horizontal room than the old
   sans. At 1440 px the top bar fits on one line; at 390 px the four tabs wrap to two rows and the
   primary CTA breaks to two lines. There is no horizontal overflow at any audited width, but the
   first impression on a narrow screen is "denser", not "broken".
3. **The dither pattern.** A 4×4 dot at 5–6 % opacity on `--bg` only; it is deliberately faint.
   On a projector it will most likely read as texture in the cream, or vanish entirely on Arcade.
   It is not applied to panels, evidence or text.
4. **Hard shadows at the viewport edge.** The 4 px offset shadow on a right-hand panel can touch
   the window edge; `.shell` carries 10 px of bottom padding so it never causes a scrollbar, but on
   a 1366×768 projector the last column sits closer to the bezel than before.
5. **Colour semantics changed on purpose.** `BLOCKED` now reads red (it used to read green, as
   "the defence worked"). That is the specified rule — red for blocked, green for allowed — but a
   judge who saw the earlier build may read the red `EXFILTRATION BLOCKED` headline as bad news
   for a beat before the words land.
6. **Uppercase labels.** `Run the 90-second proof` renders as `RUN THE 90-SECOND PROOF`; the
   screen-reader text and the DOM text are unchanged.
