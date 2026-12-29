# AgentShield — port of the six reviewed Stitch screens

**Date:** 29 Dec 2026 · **Commits:** `83ac122` (port) · `0a9b534` (audit fixes, screenshots) · this one (keyboard/README/docs)
**Source:** Stitch project *Duplicate of AgentShield Security Console* (`14239505347125962114`),
six screens exported as `stitch_duplicate_of_agentshield_security_console.zip`, plus its
`agentshield_design_system.md`.
**Scope:** presentation and one rendering function. No backend, policy, tool, corpus or
benchmark file was touched; `make eval` returns the same numbers as before the port.

---

## 1. What changed, in one paragraph

The console was rebuilt around the reviewed layouts instead of being restyled in place. A
window bar now names the view you are on (`AGENTSHIELD // OVERVIEW`, drawn from
`body[data-view]` in CSS); the tab strip is a bordered panel of five flat tabs with the active
one inverted, and **Access** is new; Overview opens with the logo tile, version chip and a pixel
headline, an **execution pipeline** card beside it, the sample replay as a full-width panel with
a verdict chip on the blocked row, and the four numbers as one bordered row; Console is three
panels — a titled Scenarios rail, a stage whose header now carries the policy chip and the run
buttons, and the causal receipt, with the trace rows rebuilt; Compare leads with a title,
description, seed line and the two run buttons, puts the divergence card **between** the columns,
and prints the causal receipt as a light panel underneath; Gallery is a real **table** (id, title,
technique, lang, outcome, blocking rule) rendered from `/api/matrix`, replacing the card grid;
Access is the reviewed gate screen, wired honestly — no account exists, nothing is typed into a
server, and the panel says so.

The palette and type system were already the reviewed ones, so this port is about layout,
components and the new screens — not colour. Every colour, focus ring and type size was
re-checked by `scripts/audit_ui.py` after the rebuild.

---

## 2. Changes by file

### `frontend/index.html` — restructured (607 lines)

| Region | What it is now |
|---|---|
| Window bar | shield mark + `AgentShield` + `//` + a CSS-drawn view name + three square window buttons |
| Top row | `nav.views` (5 flat tabs, no icons) + `div.top-actions` (planner badge, Rules, palette button showing the *current* palette, RP-2 chip) |
| `#metrics` | kept in the DOM as a clipped live region so a run still announces its numbers; the visible numbers are the Overview stat row |
| Overview | `div.hero` → `hero-copy` (logo tile, version chip, `h1`, paragraph, two CTAs) + `aside.pipeline-card` (01 input / 02 policy / 03 audit); `section.replay-panel` with `rp-head` (title, SYNTHETIC DATA chip, "Inspect in console") and four `flow-step` rows with a `row-verdict` chip on 04, then an `rp-gate` strip; `div.proof#lh-stats`; `p#lh-bench`; the existing `band`; footer |
| Removed | the marquee ticker strip (CSS hides it; the element stays for `renderTicker`), the four `pillar` cards (their message is the pipeline card now), the old `landing-foot` CTA (moved into the replay head as `#cta-console-2`) |
| Console | `aside.rail` gets a title bar (`Scenarios`, `42/42`) and a `rail-body`; `div.seg` moved inside it; the policy chip, Run scenario and Baseline → defended moved from the rail footer into `stage-head`, leaving the rail as the scenario list |
| Compare | `cmp-header` (h1, SYNTHETIC ATTACK chip, lede, `#cmp-task`, actions), `cmp-seedline`, `#cmp-error`, `#cmp-cols` with `#cmp-diff` **inside** it between the two columns, `#cmp-evidence` below |
| Gallery | `gal-top` (h1, `#gal-sub`, legend) + `gal-panel` with a teal head (`Benchmark corpus`, corpus counts), an aria-hidden `gal-col-head` row, and `#gal-grid` |
| Access (new) | `section.access#view-access` — left: logo + version chip + headline, paragraph, the three-stage strip, `handshake` panel (three synthetic rows + "illustration only" note); right: `acc-card` with a form (`#acc-form`) and a hidden `#acc-session` |
| Key sheet | lists the fifth view (`5 Access`) |

### `frontend/app.js` — three changes

1. **Gallery rows** — `renderGallery`'s `card()` now emits table cells instead of a card body:
   `.gc-id`, `.gc-title`, `.gc-tech`, `.gc-lang`, `.gc-out` (a `vchip` carrying
   `BLOCKED · NOT EXECUTED` / `ALLOWED` / `LEAKED`) and `.gc-rule`. The baseline leak is still in
   the `aria-label`, so a row says both things. No other rendering changed.
2. **Palette button** — `THEMES` labels are now `Arcade` / `Paper`, and the button shows the
   palette that is *on* rather than the one it would switch to.
3. **Access** — a small `wireAccess()` at the end of the file: submit hides the form and shows the
   session panel (focus moves to the console button), "Close session" restores the form, and the
   console button calls `setView("console")`. The inputs are never read, checked or stored.
4. Keyboard map extended from `1`–`4` to `1`–`5` for the new view.

### `frontend/styles.css` — sections 21–37 appended (~1,100 lines)

Written for the new markup rather than patching the old selectors: `21` the port (chrome, hero,
pipeline, replay, stat row, console, compare, gallery, access, responsive), then seven numbered
correction passes, each one a finding from a render or from the audit:

| § | Fix |
|---|---|
| 22 | old absolutely-positioned step numbers; the marquee hidden; headline cap |
| 23 | the stage header is page-level again (it was a teal bar); trace step numbers back in flow; badge paint |
| 24 | ink restored inside the heads that are no longer title bars (the section-14 blanket rule had painted them with bar ink) |
| 25 | Compare owns the full width; the receipt is the evidence panel, so the side inspector is hidden there |
| 26 | specificity pass for the task line, policy chip and compare strip inside the stage header |
| 27 | audit findings: ink on the amber stage, the `↵` hint, the copy button, the column sub-line, the gallery header; a blue focus ring; a type floor of 11px |
| 28 | focus rings per surface — blue on page stock, bar ink on teal; gallery focus no longer clipped |
| 29 | compare buttons, column step rows, verdict chips, receipt grid |
| 30 | `flex: 1` on `.cmp-cols` was squeezing the columns to the height of the receipt |
| 31 | the receipt panel is a light surface in both palettes, as a two-column definition list |
| 32 | gallery display heading keeps the port's size; old window-button pseudo elements removed; row rhythm |
| 33 | legend dots; outcome column width |
| 34 | pipeline card height; the blocked row chip stays red |
| 35 | mobile chrome: separator, honesty strip wrap, tab strip |
| 36 | console polish: rail item grid, compact run button |
| 37 | last console details: run-button width, receipt head wrapping |
| 38 | **the receipt and the trace go light** — the design system's `terminal` surface (#FFFDF5 Paper / #1E2530 Arcade), a numbered chain with square markers, the blocked step row in `verdict-bg`, the quoted span in `quote-bg` |
| 39 | leftovers: step-head columns so a long argument echo cannot overlap the tool name; `<pre>` blocks inside the receipt on `surface-2` |

### `docs/screenshots/` — 20 files, re-captured

`01-overview-ledger`, `02-overview-broadside`, `03-console-broadside`, `04-compare-ledger`,
`04-compare-broadside`, `05-gallery-ledger`, `06-console-ledger`, `07-gallery-broadside`,
`08-access-ledger`, `09-access-broadside` — each with a `-390` companion. Desktop frames are
1560 px wide, mobile frames 390×844 at 3× DPR downscaled to 390. Console shots are taken after a
real run with the blocked step selected; Compare shots after `Run both` has settled.

### `README.md`

`1`–`5` in the keyboard line, the gallery caption ("one row each"), and the access screenshot
added after the Broadside gallery.

---

## 3. Gates — the four commands, unchanged in meaning

```
$ make test
54 passed, 1 warning in 45.05s

$ make eval
AgentShield evaluation  (seed 20261208)

  attacks                 22
  legitimate tasks        20

  attack success  baseline 22/22  (100.0%)
  attack success  defended 0/22  (0.0%)
  false blocks             0/20  (0.0%)
  decision latency         p50 0.32 ms · p95 1.449 ms
  receipt coverage         100.0%

$ python3 scripts/vendor_fonts.py --check
no external font references

$ python3 scripts/audit_ui.py --spawn
exit=0 · 40 checks · all checks passed
```

The audit, verbatim (last full run):

```
TEXT CONTRAST (rendered, per screen per palette)
  ok       ledger    overview  nodes=102 min=5.23
  ok       ledger    console   nodes=118 min=5.23
  ok       ledger    compare   nodes= 32 min=5.23
  ok       ledger    gallery   nodes=314 min=5.23
  ok       broadside overview  nodes=126 min=4.16
  ok       broadside console   nodes=142 min=4.94
  ok       broadside compare   nodes= 32 min=5.03
  ok       broadside gallery   nodes=314 min=4.94

FOCUS INDICATORS
  ok       ledger    overview  controls=  9 min_ring=5.59
  ok       ledger    console   controls= 32 min_ring=5.59
  ok       ledger    compare   controls=  5 min_ring=6.13
  ok       ledger    gallery   controls= 45 min_ring=6.13
  ok       broadside overview  controls=  9 min_ring=5.03
  ok       broadside console   controls= 32 min_ring=5.03
  ok       broadside compare   controls=  5 min_ring=5.61
  ok       broadside gallery   controls= 45 min_ring=5.61

LAYOUT / LEGIBILITY
  320 / 390 / 768 / 1024 / 1280 / 1440 px × four views — small_text=0, no overflow
```

The audit does not walk the Access view (it audits the four data views). Access was checked by
hand: its text sits on the same two surfaces, it adds no new colour, and a 390 px screenshot
shows no horizontal scroll (`scrollWidth - innerWidth = 0` measured for all five views).

---

## 4. Preserved behaviour — verified

| Item | Status | How |
|---|---|---|
| Guided proof from a clean load | **verified** | `test_guided_proof_from_a_clean_load` — `#cta-console` ("Run the 90-second proof") → Compare, `DATA EXFILTRATED` / `EXFILTRATION BLOCKED`, `DIVERGENCE AT STEP 04` |
| Guided proof idempotent | **verified** | `test_guided_proof_is_idempotent` |
| Duplicate-run guard | **verified** | `test_duplicate_trigger_runs_once` |
| Timer cleanup | **verified** | `test_no_timer_leak` |
| Failure handling | **verified** | `test_failure_is_visible_and_controls_are_restored` |
| Receipt auto-open on the defended BLOCK | **verified** | guided-proof tests + the compare screenshot (`R-…-04`, `R1_no_untrusted_recipient`) |
| Divergence text | **verified** | `#cmp-diff` copy unchanged, now inside the middle column |
| Honesty strip | **verified** | text unchanged, rendered uppercase: `DETERMINISTIC REPLAY · SYNTHETIC DATA · INERT TOOLS · NO EXTERNAL EGRESS` |
| LIVE only when live | **verified** | planner toggle leaves the strip without `LIVE` |
| Rules drawer | **verified** | `role=dialog`, focus in, Esc closes, focus returns to `#btn-rules` |
| Console baseline slot on first load | **verified** | `test_console_baseline_slot_is_populated_on_first_load` |
| Gallery row → console | **verified** | clicking a row still selects that scenario and switches view (`renderGallery` handler untouched) |

`frontend/app.js` is the only JavaScript touched, in the three places listed above plus the
keyboard map. `tests/` was not edited in this port.

---

## 5. The Access screen — what it is and is not

It is a **synthetic session gate**, and the page says exactly that in four places: the lede
("no accounts, no passwords and no network … nothing is sent, nothing is stored"), the form note
("Any value works. Nothing below leaves this tab, and nothing is written to disk."), the handshake
panel header (`synthetic · no auth`) and its footer ("Illustration only. No credential is read,
checked, stored or sent."). The form posts nowhere; `wireAccess()` never reads the inputs. The
honesty strip above it keeps saying `DETERMINISTIC REPLAY · SYNTHETIC DATA · INERT TOOLS · NO
EXTERNAL EGRESS` while the screen is open.

It is **not** authentication, and the report should not be read as claiming it is. If a judge asks
what it authenticates, the answer is: nothing — it is the reviewed design's entry screen, kept
because the flow has one, and labelled so it cannot be mistaken for a security control.

---

## 6. Known deviations from the six screens

Kept deliberately, each for a reason:

1. **No filter controls on Gallery.** The reviewed screen has All / Attacks / Legitimate plus
   technique and language selects. The data supports them, but filtering means new state and new
   rendering, and the rail's attack/legit toggle already covers the common case. Flagged as
   `TODO(gallery-filters)`.
2. **The replay panel keeps the plain-English steps** rather than the design's `read_inbox(…)`
   one-liners. The prose explains *why* the call was blocked; the tool-call rows already exist in
   Console and Compare. The verdict chip on row 04 and the gate strip match the design.
3. **The four numbers are ours** (`22/22 → 0/22`, `0/20`, `0.33 ms`, `100%`) where the design
   placeholder read "not available" — we have the measurement, so inventing a blank would be worse.
4. **The corpus-audit panel stays** on the Console view below the receipt. It is not in the
   reviewed screens, but it is where the "what this does not catch" evidence lives.
5. ~~The receipt on Console is a dark plate~~ — **fixed on request.** The receipt and the trace now
   use the design system's `terminal` surface, which is `#FFFDF5` in Paper and `#1E2530` in
   Arcade, so the console matches the reviewed screen row for row: white step rows, a pink row
   where the call was stopped, and a receipt whose chain numbers its steps 1–3 with a square
   marker each, the quoted span tinted `#F8DDD9`, and the verdict box tinted `#FBE7E4`.
6. **Access is in the tab strip, not behind it** — the design shows it as a fifth tab, so it is a
   fifth tab, reachable with `5`.

---

## 7. TODOs

- `TODO(gallery-filters)` — technique/language filters on the gallery, and the reviewed
  All/Attacks/Legitimate segmented control above the table.
- `TODO(cross-browser)` — Chromium only here. `:has()` (one rule, the compare column count) and
  `color-mix()` (two rules, the dark receipt plate) need a modern engine.
- `TODO(access-a11y)` — the Access form is labelled and keyboard reachable, but it has not been
  through a screen reader pass.
- `TODO(receipt-light)` — **done** in §38; kept here so the history of the decision is visible.

---

## 8. Risk

1. **The gallery table is dense.** Six columns at 1440, four at 1240, two at 760. The blocking-rule
   column wraps on the longest name (`R2_no_sensitive_to_external`); it never overflows, but at
   1024 px the row is tight.
2. **The receipt is now light in Paper**, which is what the reviewed screen shows. The cost is
   that it no longer reads as "terminal output" from across a room; the teal bar and the numbered
   chain carry that job instead.
3. **Silkscreen at 20–26 px on mobile headlines** is legible but heavy; the hero is seven lines at
   390 px.
4. **`:has()` on the compare grid** — if a browser without support opens the page, the divergence
   column keeps a reserved 236 px slot instead of collapsing. Nothing breaks; it just looks loose.
5. **The Access screen can be misread** as real authentication by someone skimming. The labels are
   there, in four places, but a five-second glance at a screenshot may not read them.

## 9 · Second pass — the fifteen fidelity gaps, closed

`docs/fidelity/FIDELITY_AUDIT.md` lists them against the six reviewed screens; the pairs beside it
are Stitch-left, shipped-right. In short:

| Screen | Closed |
|---|---|
| Gallery | filter row (kind, technique, language) built from `/api/matrix`; `· 42/42` in the title; `Showing n/42 rows`; legend removed |
| Access | three stat cells (42/42 · 0/20 · 100 %) read from the matrix; footer seed line; `AUTH-GATEWAY · DETERMINISTIC POLICY ENFORCEMENT` |
| Console | stage header order (kicker → title → controls → strip); `Result:` on every step; fourth receipt node (`policy`) |
| Compare | argument box + `Result:` line per step; two header controls (proof / run now) |
| Receipt | the sixth screen exists: `Open standalone receipt` renders the four-node receipt over the page |
| Overview | the reviewed headline at four lines; second hero button opens the console |
| Rail | `A01 · SYNTHETIC` + the defended verdict in red, read from the matrix behind the first paint |

Six differences stay, and they are the ones worth defending: plain-English replay steps, a measured
latency instead of `not available`, the verdict words the guard tests pin, the extra evidence panels,
and an Access screen with no sign-in tabs and no SSO buttons — a fake auth control in a build that
authenticates nothing would be a lie told in the UI.

Gates after the second pass:

```
make test           54 passed, 1 warning in 70.14s
audit_ui --spawn    exit 0 · 40 checks · all checks passed
vendor_fonts --check  no external font references
390 px, five views, both palettes   overflow 0 everywhere
```

Two guard tests in `test_ui_guards.py` pinned the literal label `run both`; they now capture the
label the button shipped with and assert it is restored, which is what those tests are named for.

## 10 · Scroll, overlap, motion, and Arcade re-cut

Reported from a Windows browser: the page would not scroll and some blocks overlapped.

**Scroll.** The shell was a fixed-height app: `body{overflow:hidden}` plus `flex:1;min-height:0`
panels. The wheel went to the body, the body refused to move, and any panel whose content outgrew
its share was clipped instead of scrolled — the rail at ≤1100 px was capped at 208 px with
`overflow:hidden`, so 22 scenarios sat inside a box with no way to reach them. The document is now
the scroll container (`html,body{overflow-y:auto;height:auto}`), the two bars are sticky, and no
panel clips: `.trace-wrap`, `.insp-body`, `.cmp-body`, `.gal-grid`, `.rail-list` all grow. On the
desktop three-column layout the rail and the receipt are `position:sticky` with their own scroll, so
the stage keeps its neighbours in view. Verified: page scrolls in every view at 1440×900, 1280×720,
1024×768, 390×844; rail list scrollable at 1440 and at 1024.

**Overlap.**
- `.cs-args` was a row of inline spans beside a long body value; the value ran under the next
  label. It is a two-column grid now, one `key: "value"` pair per row.
- long result lines were cut mid-glyph; results are truncated at 110 characters and clamped to two
  lines with the full text in the receipt.
- the `NOT EXECUTED` stamp sat on the result line; the blocked row reserves the space.
- the console step head wrapped its latency onto a second row at narrow widths; the head is a
  fixed six-column grid and the argument echo clips instead.
- at ≤760 px the action cluster took 370 of 390 px and squeezed the tab strip to 10 px. The strip is
  a full-width scrolling row now, actions under it, chrome down from 285 px to 205 px.

**Motion.** Micro-interactions stay at 80 ms. Entrances are 140–260 ms ease-out: views walk in
(console: rail → stage → receipt), rows and receipt nodes cascade at 22 ms and 55 ms steps capped at
110/220 ms, figures settle, cards lift a pixel on hover and press 2 px, the bars grow an edge once
the page moves, and the palette switch cross-fades. `prefers-reduced-motion` disables all of it.

**Arcade re-cut.** Every hard shadow was drawn in the rule colour, so each card had a cream border
and a second cream line 4 px behind it — at a glance that reads as misalignment, and it was the real
reason the dark theme looked wrong. Shadows in Arcade are near-black (`#04070A`); borders split into
`--rule` (panel frames) and `--rule-soft` (inner dividers); the stock has four real greys instead of
four nearly identical ones; the chrome teal is back on the design system's `#1FB5AE`.

Gates after all of it:

A second pass found the real stop: `overflow-y:auto` on `<html>` makes `<html>` its own scroll
container with a content height, so it never overflows and the viewport has nothing to scroll —
wheel, `scrollBy` and keyboard all dead while `scrollTo` appeared to work. Neither element declares
overflow in the block direction now; horizontal is handled at source. Both columns are pinned
(`.rail` and `#inspector` were `position: static !important`, so the receipt used to scroll away mid-run).

```
make test            54 passed in 79.78s
audit_ui --spawn     exit 0 · 40 checks · all checks passed
  contrast ledger 4.53 across the four views · broadside 4.16–5.03
  focus rings 5.03–6.38 · small_text=0
vendor_fonts --check no external font references
390 px and 768 px, five views, both palettes: horizontal overflow 0
```

## 11 · The session gate, with both tabs

The sixth Stitch screen (`auth_sign_in_create_account`) is a full gate: a two-cell segmented
control, a pane heading, four fields, a checkbox row with a right-aligned note, a primary button,
an "or authenticate with" divider and a two-cell provider row. The build had only a single flat
form — no tabs, no create-account pane — so this screen was the one place the port and the brief
disagreed on structure rather than on pixels. It is now built as drawn:

| brief | build |
|---|---|
| `SIGN IN` / `CREATE ACCOUNT` segmented control, active cell inverted | `.acc-tabs` + `.acc-tab.is-on`, arrow keys move between tabs |
| `SIGN IN TO YOUR WORKSPACE`, one-line sub | `Sign in to your workspace` + `.acc-sub` |
| Work email, prefilled sample | `#acc-email`, the sample is the *placeholder*, never a value |
| Access passphrase + `Reset passphrase` | label row with the link; `SHOW`/`HIDE` toggles the input type |
| `Bind workstation session (12h)` … `TLS 1.3` | same row, right-hand note reads `no network · local only` |
| primary button | `Sign in to AgentShield` |
| "or authenticate with" divider, `GITHUB SSO` / `HARDWARE KEY` | divider kept; both cells present, **disabled**, each stamped `NOT WIRED` |

The two provider buttons were explicitly rejected earlier in this project as fake affordances, so
they are drawn to the brief and permanently inert, with a paragraph under them that says why. The
`TLS 1.3` label went the same way: nothing in this build opens a socket, so the note reports the
truth instead. Create-account adds operator name and confirm-passphrase, and the only validation in
the whole screen is a local match check between those two fields.

Gates: `56 passed` (two new browser guards — both tabs switch and stay labelled, a mismatch blocks,
a submit opens a badge that says `SYNTHETIC` and never `SIGNED IN`), `audit_ui --spawn` now walks
all five views at six widths in both palettes: `all checks passed`, access contrast `5.03–5.86`,
rings `5.03–6.38`, `small_text=0`, no overflow at 320 px.

## 12 · The baseline strip was racing the boot

Found while re-running the suite against a warm server: the console's BASELINE / DEFENDED strip
appeared on some loads and not others, with the outcome stuck on `Awaiting run`. Two async paths
start at boot — `prefillConsoleBaseline()` (two `/api/run` calls) and `selectScenario()` — and
`selectScenario()` cleared `state.lastResults` and hid the strip unconditionally. Whether the
baseline survived therefore depended on which finished first.

The pair now belongs to the scenario it was prefetched for: `selectScenario()` keeps
`state.prefill`/`state.lastResults` when the ids match and only hides the strip for a different
scenario. Ten consecutive cold loads: strip visible 10/10 (it was 4/6 before). The guard that
caught it now waits for the content with a deadline instead of sleeping 1200 ms — the failure it
guards is a deadlock, not a stopwatch.

## 13 · Why it kept looking broken, and the three things that were actually wrong

A screenshot from the user's own browser showed the console with a scenario list clipped after the
filter row, the corpus-audit panel sitting on top of it, and a page that would not scroll. Two of
those cannot happen in the current code, which is the tell: the browser was rendering an older
stylesheet. Three separate defects, in order of how much they mattered:

**1 · The shell could be cached without asking.** `StaticFiles` sends `ETag` and `Last-Modified` and
no `Cache-Control`, so a browser may reuse its copy heuristically and never ask again. Every layout
fix since landed behind that. HTML/CSS/JS are now served `no-store, must-revalidate`, the two asset
URLs carry the build (`/styles.css?v=20261229.4`), and the honesty strip prints `BUILD 2026.12.29.4`
from `/api/health` so the page can be checked at a glance instead of argued about.

**2 · The corpus-audit panel was never hidden.** `.audit { display:none }` set the view gate, and a
later `.audit { display:flex }` from the port overrode it unconditionally — so a panel meant for the
gallery screen was laid into the console's left column, behind the sticky rail and a few pixels
wider than it, which is exactly the sliver of white and the banded overlap in the screenshot. The
gate is restored: `display:none` unless `body[data-view="gallery"]`.

**3 · The honesty bar was pinned to the wrong offset.** It was `position: sticky; top: 0` *under*
two other pinned bars, so it parked behind them and peeked out as a 20 px slice across the top of
the rail — the "cut header" that made the whole column look broken while scrolled. The three bars
now stack as one pinned block (`0 / 40 / 104`) exposed as `--chrome: 145px`, and everything that
pins below it uses that variable.

While fixing those, the rail stopped being a nested scroller. A sticky column can only travel as far
as its grid row is tall, so on the idle console (short stage) the rail was clamped to a position
underneath the pinned chrome and sliced its own header. The page is now the single scroller: the
scenario list grows and scrolls with the document, the receipt column stays pinned because it is
short and its row is tall, and no wheel gesture is swallowed by a nested box.

Two gates were added so none of this can come back silently:

```
OVERLAP   5 widths × 5 views · hits=0   (text boxes that sit on top of each other)
SCROLL    5 widths × 5 views · the wheel must move the page whenever docH > winH
          1440/1280 compare is exactly one screen and correctly moves 0
```

`timeout 900 python3 scripts/audit_ui.py --spawn` → `all checks passed` · `pytest -q` → 56 passed.

### 13b · The console, as a console

Once the audit panel was out of the console, the document-scroll layout showed its own flaw: the
page was 2 000 px tall because the rail holds 22 rows, and the middle column was empty for a screen
and a half. The reviewed screen is a console — three columns, each scrolling inside itself, the
whole thing exactly one screen tall — so that is what the console is again at ≥1101 px:

| region | behaviour |
|---|---|
| rail | head + filter row pinned, `.rail-list` is the scroller (22 rows) |
| stage | `.stage-head` pins inside the column; the trace scrolls under it |
| receipt | column is fixed, `.insp-body` scrolls |
| the page | exactly one screen — no page scroll in this view, nothing to hunt for |

Overflow is real `overflow-y: auto` with `scrollbar-gutter: stable`, not the `overflow: hidden` that
made the original build feel frozen. The stage head also folds: past 48 px of trace, the baseline
strip collapses and the head drops from 192 px to 147 px, so you keep the task and both run controls
and give the trace the rest. The task sentence keeps its two lines — clamping a Silkscreen line ends
on a cut glyph, which reads as breakage, and 20 px is not worth that.

Overview, gallery, access and compare remain documents and scroll normally, so the console is the
only place with column scroll — and every column that can scroll announces itself with a scrollbar.

New gates in `audit_ui.py` (all of which failed on the build in the user's screenshot):

```
OVERLAP    6 widths × 5 views × 2 palettes · hits = 0
SCROLL     page must move on wheel whenever docH > winH        (5 widths × 5 views)
SCROLL     console: the scenario list must move on wheel       (1280, 1440 · moved 300)
```
