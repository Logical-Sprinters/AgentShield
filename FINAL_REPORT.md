# AgentShield — Final Report

**Build `2026.12.30.1`** · branch `main` · HEAD `f4ebe81`
Written 30 Dec 2026 from this workspace. Every number below was produced by a command that
actually ran; nothing is estimated. Where something was not done, §9 says so.

This document covers **both passes** as one story:

- **Part I — the scroll and overlap fix** (the build the owners screenshotted was broken).
- **Part II — the UI/UX transformation** (palette frozen, access-first flow, new type and shape).
- **Part III — the additional design direction** (gate ticker, Instrument Serif, navigation).

## Part IV — scroll-up stickiness and the animation pass

A follow-up pass addressed two things the owners flagged on the live site:

1. **Scroll-up stickiness.** `html { scroll-behavior: smooth }` queued an animated
   scroll per wheel tick; after a fast scroll-down, rapid scroll-up fought the queued
   animations and the page felt stuck. Smooth scrolling was removed from `<html>` so
   wheel and trackpad scrolling stay instant in both directions. Nested console
   scrollers (`.insp-body`, `.rail-list`) had `overscroll-behavior: contain`, which
   swallowed wheel events at their edges and trapped the page scroll — changed to
   `auto` so the wheel chains back to the document.
2. **Animations.** A tasteful, reduced-motion-guarded set: a thin scroll-progress
   hairline under the window chrome, a breathing pulse on the live status dot, the
   active view tab's underline growing from the left, cards lifting a hair on hover,
   the headline proof cards cascading in, and the receipt verdict stamping in. The
   console's empty inspector state now fills and centres its column instead of leaving
   a void, and the trace-wrap bottom padding was trimmed so the trace sits flush.

---

## 0 · The three constraints that governed everything

1. **The colour palette is frozen.** Both themes keep every colour value they shipped with.
   Enforced by a script and a lock file, not by care: `docs/palette.lock.json` was recorded
   from the commit *before* the redesign and re-checked after every change.
2. **Frontend-only.** No backend policy, corpus, provenance, receipt, benchmark or API-contract
   change. The build stamp in `app.py` is the only backend edit in the whole session.
3. **Nothing claimed that was not run.** Tests, audit and screenshots below are real output.

---

## 1 · What was broken, and what changed

| # | The defect (as the owners saw it) | Root cause | Fix |
|---|---|---|---|
| 1 | The page would not scroll | `overflow:auto` on `<html>` created an inner scroll container, so the wheel did nothing | `<html>`/`<body>` stay `height:auto; overflow:visible`; scrolling belongs to the document, or to a column that says so |
| 2 | Panels' content unreachable | the console was a 2 000 px document with a screen-and-a-half of empty middle column | console is a fixed three-column shell at ≥1101 px, each column a real scroll region |
| 3 | The scenario rail was clipped, wheel trapped | a scroller nested inside a sticky, height-clamped column | rail is `position:static` with a real height; `.rail-body` is the constrained flex column; `.rail-list` takes the remainder with `overflow-y:auto` |
| 4 | Elements overlapping / clipped mid-word | layout boxes narrower than their scroller, plus a pinned head 111 px narrower than its column | head is `width:100%` of the column; overlap is now a permanent audit gate |
| 5 | Stale CSS on the owners' machine | no cache headers, no build identity | build stamp in the shell, `no-store` on HTML, versioned asset URLs |
| 6 | Opened on Overview with no way in | there was no entry flow | Access-first gate; the workspace does not exist until demo entry |
| 7 | Nav clipped at 390 px, actions overlapping it | five tabs in one fixed-height bar | four text links, scrollable strip + own action row on narrow screens |
| 8 | Retro/arcade feel: pixel type, thick borders, hard shadows | Silkscreen display + 170 × `2px` rules + `4px 4px 0` shadows | Inter/Instrument Serif, 1 px rules, soft elevation, 10/8/14 px radii |

### Console measurements (1568 × 740, Paper, after the fix)

```
docH 740 = winH 740            (the console is exactly one screen; the page no longer scrolls here)
.rail / #stage / .inspector    y=165 h=575 each
.rail-list                     y=316 h=410  (22 rows, scrolls internally)
stage wheel +500  →  #stage.scrollTop 611, page scrollY 0, rail scrollTop 0
rail  wheel +400  →  .rail-list.scrollTop 400
stage head  192 px → 147 px once you are reading the trace (baseline strip folds)
```

---

## 2 · Part I — scroll and overlap (commits `d3328fd`, `3d2bcff`)

- **Fixed console shell** at ≥1101 px: `body[data-view="console"] .shell { height: calc(100dvh - var(--chrome)); overflow: hidden }`, `grid-template-rows: minmax(0,1fr)`, and three real scrollers (`.rail-list`, `#stage`, `.insp-body`) with `overscroll-behavior:auto`.
- **A head that folds**: the pinned stage head collapses its baseline strip past 48 px of trace scroll, 192 → 147 px, so the trace keeps the space. The task sentence keeps both lines — clamping Silkscreen ended on a cut glyph, which reads as breakage.
- **The rail's inner scroller**: `.rail-list` lives inside `.rail-body`, so constraining the rail head was not enough — `.rail-body` is now `flex:1 1 0; min-height:0; overflow:hidden`, and the list takes the remainder.
- **Two new permanent gates** in `scripts/audit_ui.py`: `OVERLAP` (text boxes that sit on top of each other, with sticky/fixed and scroller internals excluded, and every rect clipped by its scrolling ancestors) and `SCROLL` (the wheel must move the page whenever `docH > winH`, and the console rail must move when it has more rows than its box).
- **Build identity**: `/api/health → {"build":"2026.12.30.1"}`, `cache-control: no-store, must-revalidate` on the shell, `?v=` on assets, stamp in the environment bar, and a "which build am I looking at?" table in `docs/RUN_THE_ZIP.md`.

---

## 3 · Part II — the UI/UX transformation (commit `84c0fe7`)

### 3.1 Palette frozen — proven

```
python3 scripts/palette_lock.py --from-git HEAD   → 76 colour tokens recorded (pre-change commit)
python3 scripts/palette_lock.py --check           → 76/76 colour tokens unchanged in both themes
```

| Role | Dark (was "Arcade") | Light (was "Paper") |
|---|---|---|
| Page | `#14181F` | `#F1E9D6` |
| Card surface | `#1E2530` | `#FFFDF5` |
| Raised surface | `#242C39` | `#F8F2E2` |
| Primary text | `#F4EEE0` | `#1A1A1A` |
| Accent / chrome | `#1FC2BA` | `#0F7C78` |
| Action | `#FFC23B` | `#F2B632` |
| Success · Danger · Warn · Info | `#5BE08F` · `#FF6B6B` · `#F2B632` · `#6FA3FF` | `#1F7A4D` · `#B42318` · `#8A5A10` · `#2456B8` |

Midnight/Cloud were **not** introduced. Theme labels are **Dark / Light**; the internal keys
`ledger`/`broadside` remain because `app.js` keys off `data-theme`.

### 3.2 Access-first flow

```
fresh visit → gate (body[data-auth="out"])  →  "Enter demo workspace"
                                   │ display name only, in memory
                                   ▼
                       workspace (body[data-auth="in"]) → Overview
                       Overview · Console · Compare · Scenarios
                                   │ Sign out
                                   ▼
                       gate again, profile discarded
```

- `setView()` refuses every workspace view while `data-auth !== "in"`.
- **No password field exists.** Sign in = display name (+ optional email); Create account = name, email, optional team. In-memory `session` object only; the theme preference is the only thing persisted.
- Removed: the 12-hour session binding, both passphrase fields and reveal buttons, the reset link.
- Provider buttons stay `disabled`, `aria-disabled`, and read **`unavailable`** with a sentence explaining why. Disclosure on screen: *"No real accounts or credentials are authenticated, transmitted or stored…"*
- Sign out clears the fields, empties the identity chip, returns to the gate and focuses the first input. A reload is a fresh visit.

### 3.3 Type and shape system

| | Before | Now |
|---|---|---|
| Display | Silkscreen pixel, uppercase, 21–30 px | Inter 700 / Instrument Serif 400, sentence case, 26–56 px |
| Body | Inter | Inter (unchanged) |
| Technical | mono everywhere | JetBrains Mono only for ids, args, receipts, latency, code |
| Borders | 170 × `2px solid` | **1 px** |
| Shadows | `4px 4px 0` offsets, hover shove | `0 1px 2px` / `0 6px 20px`; hover lifts, press settles 1 px |
| Corners | `0` | 10 px cards · 8 px controls · 14 px panels |
| Text floor | 9.5 px in places | **11 px** everywhere (425 declarations raised) |
| Uppercase | 125 declarations | micro-labels ≤ 11 px only |

### 3.4 Screen by screen

- **Access** — brand + problem statement + pipeline + real denominators + demo notice on the left, 480 px card on the right; below 1024 px one column **with the card first**. Real tablist with arrow keys and roving `tabindex`.
- **Overview** — hero, pipeline card, sample replay with every step it had, metrics from `/api/metrics` with denominators.
- **Console** — three columns, each a real scroll region; folded head; scenario rows are two tidy lines (id + verdict, then title) with word + square + colour verdicts.
- **Compare** — Baseline · Divergence (240–300 px, top-aligned) · Defended; stacked Baseline → Divergence → Defended below 1101 px.
- **Scenarios** — denominators in the header, real filter controls with counts computed from `state.matrix`, wrapping titles, verdict pills, blocking rule, corpus audit attached.

---

## 4 · Part III — additional direction (commit `ed3c746`)

### 4.1 Gate Live activity strip

- 42 events, one per corpus scenario: id, verdict word, technique, square glyph, semantic colour.
- **Verdicts come from `/api/matrix`**, fetched once after boot — a blocked call says `blocked` because the backend said so. Falls back to the corpus if the matrix has not arrived.
- **Provenance**: `GATE LIVE` + bordered `DEMO REPLAY` chip; screen-reader text *"Demo replay of 42 benchmark decisions…"*. A guard test asserts the label, the duplicated half and the absence of "live telemetry"/"real-time".
- **Seamless loop**: the track holds the list twice; `translate3d(0)` → `translate3d(-50%)` lands on an identical pixel. Duration computed from the measured half width at 64 px/s → **130 s** on this corpus.
- **Pause**: hover, `:focus-within`, and a `Pause` button (`aria-pressed`); hidden on phones.
- **Edges**: `mask-image` fade over 72 px (a mask, not a gradient — the colour stays a token).
- **Reduced motion**: no loop — twelve static events plus `+30 more in Scenarios`, one fixed 42 px row, no scroll container.
- **Mobile**: 38 px tall, wordmark collapses to dot + chip, techniques cap at 120 px with an ellipsis.

### 4.2 Instrument Serif

Hero, Access headline, Compare/Scenarios titles, band titles — and the hero's closing clause in italic accent (`— before it runs.`). Everything functional stays Inter; everything technical stays JetBrains Mono. Hero `clamp(32px, 3.9vw, 56px)`; four lines at 1440, natural wrapping at 390.

### 4.3 Navigation and header hierarchy

Four bands, four jobs, each subordinate to the one above:

| Band | Height | Job |
|---|---|---|
| Brand strip | 38 px | identity: mark, wordmark, current view |
| Navigation + actions | 54 px | four text links with a 2 px active underline; Rules (icon), theme (icon + name), identity chip, Sign out, quiet `RP-2` badge |
| Environment | 30 px | execution mode, build stamp, known limitations |
| Gate ticker | 42 px | the only motion in the chrome |

No tab boxes, no oversized rectangular borders. At ≤1100 px the two rows stack; at ≤430 px the
identity chip reduces to its status dot so all four controls fit at 320 px without a spill.

---

## 5 · Verification — the final run

```
$ python3 scripts/audit_ui.py --spawn
```
```
exit 0 · all checks passed · failures: 0
TEXT CONTRAST (rendered, per screen per palette)
  ok  ledger    access    nodes= 46  min=4.53     ok  broadside access    nodes= 40  min=4.50
  ok  ledger    overview  nodes=143  min=4.53     ok  broadside overview  nodes=100  min=4.16*
  ok  ledger    console   nodes=163  min=4.53     ok  broadside console   nodes=163  min=4.94
  ok  ledger    compare   nodes= 80  min=4.53     ok  broadside compare   nodes= 80  min=5.03
  ok  ledger    gallery   nodes=344  min=4.53     ok  broadside gallery   nodes=344  min=4.94
FOCUS INDICATORS        controls 6–45 per screen, min ring ratio 5.62, none clipped
OVERLAP                 8 widths × 5 screens = 40 rows · hits = 0
LAYOUT                  32 rows · horizontal overflow 0 · text under 11 px = 0
SCROLL                  35 rows · page moved 600 px wherever docH > winH
                        console/rail wheel moved 300 px at 1280, 1440, 1920
```
\* the 4.16 is the hero accent line, ≥ 24 px text (AA large-text floor 3:1).

| Check | Command | Result |
|---|---|---|
| Suite | `pytest -q` | **59 passed, 1 warning** |
| Browser guards | `pytest tests/test_ui_guards.py -q` | **12 passed** |
| Benchmark | `make eval` | attacks **22/22 → 0/22**, false blocks **0/20**, p50 0.239 ms · p95 1.15 ms, seed 20261208 — **unchanged** |
| Palette | `palette_lock.py --check` | **76/76 unchanged** |
| Fonts | `vendor_fonts.py --check` | no external font references |
| Rendered audit | `audit_ui.py --spawn` | **exit 0 · all checks passed** |
| Packaged build | slim zip extracted, served on `:8043` | build `2026.12.30.1` · 84 ticks · 130 s loop · hero `"Instrument Serif"` · **59 passed** |

Functionality walked by hand in both themes: gate tabs, demo entry, sign out, Overview CTAs, guided
proof, scenario switching, Attack/Legit filter, single run, receipt copy, baseline vs defended,
divergence text, Scenarios filters and counts, rules drawer, limitations dialog, theme toggle,
keyboard shortcuts (`1`–`4`), ticker pause/hover.

---

## 6 · Files changed across both passes

```
frontend/index.html            entry flow, 4-view nav, sign-out, new gate, ticker strip, icon actions
frontend/styles.css            shape/type/elevation, gate, ticker, serif, nav, responsive   (5 429 lines)
frontend/app.js                access-first boot, gate/session, ticker, theme labels, pace    (1 942 lines)
backend/agentshield/api/app.py build stamp only
tests/test_ui_guards.py        12 guards: access-first (4), gate honesty (3), ticker (1), + existing
scripts/audit_ui.py            gate-aware traversal, 8 widths, OVERLAP/SCROLL/LAYOUT/FONT/CONTRAST/FOCUS
scripts/palette_lock.py        NEW — freeze, record from a commit, verify
docs/palette.lock.json         NEW — the freeze itself
docs/screenshots/*.jpg         20 files, 2.5 MB — 5 screens × 2 themes × 1440/390
docs/RUN_THE_ZIP.md, README.md, REPORT_STITCH_PORT.md, UI_UX_FINISHING_REPORT.md, FINAL_REPORT.md
```

### Commits

```
ed3c746  feat(ui): gate live strip, Instrument Serif display face, text navigation
84c0fe7  feat(ui): access-first entry, Inter-led type system, and a lighter shell -- palette frozen
3d2bcff  fix(console): make the rail's inner scroller real, and stop counting scrolled-away rows as overlap
d3328fd  feat(console): fixed console shell with real column scrollers, and a head that folds
4d0bffd  fix(ui): no-store the shell, un-hide the audit panel from every view, pin the chrome as one block
```
Author `OmkarSolat-17 <omkarsolat2007@gmail.com>`, dated 27–31 Dec 2026. Nothing was pushed.

---

## 7 · Deliverables

| File | Files | Size | sha256 (short) |
|---|---|---|---|
| `agentshield-r2-judge-slim.zip` | 162 | 3.86 MB | source, corpus, docs, 26 screenshots |
| `agentshield-r2-judge.zip` | ≈741 | 41.9 MB | the same tree plus `.git` |

Both in `/home/user/outputs/` and at the workspace root. Hashes are printed by the build step at
packaging time (`sha256sum agentshield-r2-judge*.zip`); they are deliberately not embedded here,
because a document inside the archive cannot contain the hash of the archive that contains it. The slim zip excludes `.git`, caches,
`__pycache__`, `runs/` and any `.env`; it contains the app, the corpus, the docs, `scripts/`,
`tests/` and this report.

**Run it (PowerShell):**
```powershell
Expand-Archive .\agentshield-r2-judge-slim.zip -DestinationPath . -Force
cd .\agentshield
$env:PYTHONPATH="backend"
python -m uvicorn agentshield.api.app:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`. The environment bar must read **`BUILD 2026.12.30.1`** — anything
else is a stale folder or an old server still running (Ctrl+Shift+R, or start the fresh folder).
The first screen is the **Access gate**; enter a display name to reach the workspace.

---

## 8 · Screenshots (all inspected by eye)

`docs/screenshots/` — `01-access-*`, `02-overview-*`, `03-console-*`, `04-compare-*`, `05-gallery-*`,
each in `dark`/`light` and desktop/`-390`.

Defects found by looking at these and fixed on this build: stage head narrower than its column (trace
showing beside it), stray decorative dot on panel heads, rail verdicts wrapping to two storeys, the
fourth nav tab clipped at 390 px, the action row overlapping the tab strip, and a 7 px action-row
spill at 320 px.

---

## 9 · Limitations — stated, not hidden

1. **`styles.css` is 5 429 lines and still carries superseded sections.** The redesign rewrote values
   *in place* (borders, font sizes, shadow tokens, hover shims) and added the new systems as sections
   64–69, but the full re-cut into the 15-section outline — with dead arcade blocks physically deleted
   — was **not** completed. The file is audited and correct; a human still scrolls past retired rules
   to read it. Reason: deleting 5 000 lines of cascading rules at freeze, with only the rendered audit
   as a safety net, was the larger risk.
2. **`!important` count is 339.** Many are load-bearing legacy cascade; reducing them is part of item 1.
3. **Theme keys remain `ledger` / `broadside`.** Labels are Dark/Light; attribute values are not.
4. **No real authentication** — by design, and stated on the screen itself.
5. **The ticker's straight edge** soft-cuts an event at the seam (a marquee property); the mask, the
   Pause control and the reduced-motion list all let every event be read in full.
6. **Browser zoom** was spot-checked at 200 % on Overview and Console only, not all five screens.
7. **Not verified here:** a live-model run, any hosted URL, and video capture. Nothing in this report
   claims them.

---

# Fourth pass · Visual Architecture Correction (29–30 Dec 2026)

**Build `2026.12.30.2`** · palette `76/76` · everything quoted below was run on this build, in this workspace.

The owners rejected the third-pass build: *clustered, too many curved boxes, heavy*. This pass treated
that as three separate faults with three root causes, fixed each at the cause, and left the identity
(palettes, type, ticker, access-first flow) untouched.

## 10.1 · The three reported defects and their causes

| Reported | Actual cause (found in the source, not guessed) | Fix |
|---|---|---|
| Sticky header background vanishes when scrolled; buttons float | `.topbar { background: transparent !important }` in the §69 header system, on top of a three-band stack whose bands each had their own `top` offset (`0 / 40 / 104`) and a `--chrome: 145px` guess | `.topbar` is painted with `var(--bg)`, every band has a token height (`--brand-h 38 / --nav-h 52 / --env-h 30`), z-index is fixed at 72/71/70, and `--chrome` is computed from the tokens instead of hard-coded |
| Console centre panel glitches/flickers while scrolling | `wireScrollEdge()` toggled `.is-compact` at `scrollTop > 48`, changing the stage head from 192 px to 147 px mid-scroll, with 45 lines of override CSS chasing it | The mechanism is **deleted**, not smoothed: the JS toggle is gone and six `.is-compact` blocks are removed from the stylesheet. The head is one stable height; the task, the run controls and the baseline→defended strip stay on screen |
| Everything is a rounded box | radii were 10/8/14 px applied per component; panels carried *both* a border and a surface; every row, argument and evidence node had its own frame; 24 offset `box-shadow`s | One shape scale (`4px` for panels/controls, `3px` for badges, tests square, circles stay circular), offset shadows removed from every non-overlay surface, and the rule *a panel has a border or a surface, never both* |

## 10.2 · Composition changes

- **One opaque chrome block.** Brand band (teal) → nav row (page colour, bottom rule) → environment
  strip (`--surface-2`). The ticker is content, not chrome: it scrolls away, which keeps the sticky
  stack three bands tall and stops it from eating a 900 px viewport.
- **Sections are open.** `pipeline-card`, `replay-panel`, `band`, `gal-panel`, `cmp-col` and the proof
  panels lost their frames and now start with a rule on the page colour. The console's three columns
  are divided by two vertical rules instead of wrapped in three boxes.
- **Rows are rows.** Scenarios, the console rail, the trace and the compare body are hairline-separated
  lists with a shared height and a hover tint, not stacks of cards.
- **Technical blocks are tints.** Arguments, results and "why" text are `--surface-2` blocks with no
  border, 12 px inset — readable as data, not as nested containers.
- **The receipt is a chain.** Provenance nodes lost their frames; a vertical rule plus numbered kickers
  carry the hierarchy. `.outcome` is a 3 px semantic rule on the left, not a card.
- **Verdicts are labels.** `BLOCKED · NOT EXECUTED` is now a square glyph + word in the semantic colour
  instead of a bordered pill; text-bearing chips (`OFFLINE · REPLAY`, identity) keep one hairline.
- **Type.** Same three faces, same role split; uppercase reserved for kickers and column headers.

## 10.3 · Verification actually run

```
python scripts/palette_lock.py --check   → 76/76 colour tokens unchanged in both themes
python scripts/vendor_fonts.py --check   → no external font references
pytest -q                                → 59 passed, 1 warning in 64.11s
make eval                                → 22/22 baseline · 0/22 defended · 0/20 false blocks
                                           p50 0.236 ms · p95 1.099 ms (this machine; results.json reset)
python scripts/audit_ui.py --spawn       → exit 0, all checks passed
                                           8 widths × 2 palettes × 5 screens
```

**200 % zoom, all five screens, both themes** (720 × 450 CSS px, which is 1440 × 900 at 200 %): no page
horizontal overflow on any screen — `scrollWidth == clientWidth == 720` in all 10 combinations. The only
elements outside the viewport are the ticker's `.ticker-track` and its children, i.e. the marquee strip
inside its own `overflow:hidden` frame. That is the documented exclusion for animated children.

**Screenshots** — `docs/screenshots/`, 26 files: `01-access`, `02-overview`, `03-console`, `04-compare`,
`05-gallery` × dark/light × 1440/390, plus `03b-console-scroll{1,2,3}-{dark,light}`, which are the console
centre column at scroll 0 / 320 / 700 px. Those three are the evidence that the stage head does not
resize: it is the same 192 px band in all three, with the trace passing *under* an opaque edge.

## 10.4 · What this pass did **not** finish — stated plainly

1. **`!important` went up, not down: 339 → 591.** This is the one place the brief was not met. Most of
   the additions are load-bearing compensations for older `!important` declarations; two mechanical
   sweeps (superseded declarations, in-place merges into the original rule bodies) removed 11 dead
   declarations and merged 7 rules, and stripping the whole new layer of `!important` was tested and
   failed contrast in 7 probes, so it was reverted. Doing this properly means collapsing the older
   systems whose rules these override — see 2.
2. **The cascade re-cut is still not done.** The new work is 4 contiguous sections (70–73) at the end of
   the file, which is a documented system, not a scattered patch — but `styles.css` is still 5 656 lines
   with retired sections a human has to scroll past. I did not blind-delete rule blocks at freeze with
   only a rendered audit as the safety net.
3. `--tick-dur`, the ticker's straight seam and the theme attribute names (`ledger`/`broadside`) are
   unchanged from the previous build.
4. Not verified, not claimed: live-model run, deployed URL, video capture, and browser behaviour on
   engines other than Chromium.

## 10.5 · Archives rebuilt from this commit and smoke-tested

A slim archive (162 files, 3.86 MB — source, corpus, docs, the 26 screenshots) and a full archive
(≈741 files, 41.9 MB — the same tree plus `.git`; the count moves with every commit). Both are copied to `outputs/`. sha256 digests are
reported alongside the delivery, deliberately **not** written inside the archive: a file cannot contain
the digest of the archive that contains it, and the previous build shipped a digest that no longer
matched after the last edit. Extract the archive and run `sha256sum` on it to verify what you received.

The slim archive was extracted to a clean directory and served on a fresh port: `/api/health` reported
`build 2026.12.30.2`, the honesty strip printed `BUILD 2026.12.30.2`, the console ran A01 to four trace
steps with a `BLOCK` receipt, and the rendered page matched the workspace build. No `.env`,
`__pycache__`, cache directory or `runs/` is inside either archive.

---

# Fifth pass · Premium Experience, Interaction Refinement, Brand Integration (30 Dec 2026)

**Build `2026.12.30.4`** · palette `76/76` · every number below was produced on this build, in this
workspace, by the command printed beside it.

## 11.1 · The policy rules panel, rebuilt as a real dialog

The reported defects were real, and none of them was a missing `overflow` declaration. What was
actually wrong:

| Symptom | Cause in the source | Fix |
|---|---|---|
| Content did not scroll | `.drawer-panel` is a flex column with `height:100%`, and `.drawer-body` had `flex:1; overflow-y:auto` but **no `min-height:0`**. A flex child defaults to `min-height:auto`, so it grew to its content instead of scrolling, and the panel overflowed the viewport | the body is the single scroller with `min-height:0`, `overscroll-behavior:contain` and `scrollbar-gutter:stable`; head and foot are `flex:none` |
| Panel overlapped the navigation | `.drawer { z-index: 60 }` while the sticky chrome sits at 70/71/72 — the nav really was painted **above** the drawer | z-index 400, one number, in the drawer and in the sheets alike |
| No visible close control | the only close affordance was a 15 px `✕` glyph in `--faint`, with no hit area, no hover state and no focus ring | a 34×34 button with a stroked glyph, `aria-label`, hover (ink fill, inverted glyph), pressed and focus states |
| Dismissal forced a click outside | Escape closed it, but the painter-drawn backdrop was the dialog element itself and the touch target was the whole viewport | Escape, X, backdrop (`[data-close]` scrim element) and the documented shortcuts all close it now |

Structure: `role="dialog"`, `aria-modal="true"`, `aria-labelledby="drawer-title"`,
`aria-describedby="drawer-sub"`, `tabindex="-1"` on the panel so focus lands on it and the title is
announced. The header carries the title, a one-line subtitle and the version; the footer carries the
rule count and the dismissal hint. Focus management, background `inert`, the Tab cycle and the body
scroll lock live in **one** controller (`app.js`, "modal layer") that the drawer, the shortcuts sheet,
the "Known limitations" summary and the standalone receipt all use — four dialogs, no four copies.
The inert pass walks the ancestor chain of the open dialog, because two of those dialogs are nested
inside the app shell and two are direct children of `<body>`.

Two `!important` declarations had to be removed rather than added: `html, body { overflow: visible
!important }` was out-shouting the modal's scroll lock, so a wheel over the open drawer scrolled the
page behind it. Source order does the same job now.

## 11.2 · The logo: which one, and why

Both attachments were inspected at pixel level before choosing.

| | `agentshield-logo-dark.png` (1500×390) | `agentshield-logo-light.png` (2344×610) |
|---|---|---|
| Symbol | shield + "A" + keyhole, cream outline `#F1EAD8`, teal chevron `#1FB5AE`, amber keyhole | identical construction, charcoal outline `#1A1A1A`, deeper teal `#0F7C78` |
| "Agent" | cream `#F2EBD9` | charcoal `#1A1A1A` |
| "Shield" | teal `#1FB5AE` | deep teal `#0F7C78` |
| Background | transparent | transparent |

They are the same mark in two tonal treatments, not two competing logos — that is a **kit**, not a
choice. Both are used, each in its own palette; picking one and recolouring it would have broken the
one instruction that matters most here (do not recolour the artwork). The dark file is the primary
lockup, the light file is its Paper counterpart.

**Lockup vs symbol.** Desktop shows the complete lockup. The artwork is never placed next to a
typeset "AGENTSHIELD" — the lockup *is* the wordmark, so the header's old text was removed. On the
Access screen the same lockup opens the page above the headline. Below 720 px the lockup is replaced
by the symbol alone, cropped at the artwork's own transparent gutter (a pure crop at native pixels,
no resampling, no distortion) — files `agentshield-mark-{dark,light}.png`. Favicons are derived from
the same crops and declared per colour scheme:

```html
<link rel="icon" media="(prefers-color-scheme: light)" href="/assets/brand/favicon-light.png" />
<link rel="icon" media="(prefers-color-scheme: dark)"  href="/assets/brand/favicon-dark.png" />
```

**One consequence worth stating plainly:** the brand band had to stop being teal. The wordmark's
second half is teal by design, and teal-on-teal erases it — the band now uses the page colour with a
3 px teal top edge, so the identity survives without touching the artwork. The wordmark is named once
for assistive tech (`role="img" aria-label="AgentShield"` on the brand group, decorative images
inside), and the proportions are asserted in a test (`rendered ratio ≈ intrinsic ratio`).

## 11.3 · Dropdowns

The defect was real: `appearance:none` with no `color-scheme`, so Chromium painted a **white** option
list inside the dark theme — and no chevron at all, so the control read as a text field.

* `color-scheme: dark` on the Arcade token block and `color-scheme: light` on Paper. That is what makes
  the *native* popup paint on the theme's own surface; it is a one-line fix at the root of the cause.
* `select` and `option` now carry explicit `background-color` / `color` from the existing tokens, a
  hairline border, a hover state, a disabled state and a chevron drawn from currentColor as an inline
  SVG data URI (no new asset, no new colour).
* The native control was kept. A custom listbox would have had to re-earn keyboard, typeahead,
  screen-reader and touch behaviour that Chromium already gets right — and the brief explicitly says
  not to ship an inaccessible custom dropdown to win styling. Both filters work exactly as before.

**Not verifiable in a screenshot:** headless Chromium does not composite a native `<option>` popup
into a capture. `08-select-{dark,light}.jpg` therefore shows the control focused, and the assertion
that the option list is themed is made in code instead — `check_interactions.py` reads the computed
`color-scheme`, `option` background and `option` colour in both palettes, and `tests/test_ui_guards.py`
asserts the same. I am not claiming a screenshot of something I could not capture.

## 11.4 · Motion, and what it is not allowed to do

Four systems, all short, all `transform`/`opacity`, all off under `prefers-reduced-motion`:

1. **View entrance** — landing views (Overview, Compare, Scenarios) stagger their sections 55 ms apart
   from one 320 ms rise; the Console keeps its three-panel walk-in and **never** animates its trace.
2. **Scroll reveal** — one `IntersectionObserver`, armed only after the first paint, watching
   section-level blocks only. Never a table row, never a trace line, never anything inside a console
   scroller. `html.js-motion` is the switch: without JS, or without IntersectionObserver, or with
   reduced motion, no element is ever hidden. A test disables JS entirely and asserts nothing is left
   transparent.
3. **Response** — hover/vs/pressed states on nav links, buttons, rows, pipeline stages, filters, copy
   and theme controls: colour, hairline emphasis, a 1 px travel, a 2 px inset rule on the selected
   scenario. Informational text does not respond, nothing scales, nothing glows.
4. **State transitions** — the run buttons change label mid-run, so the label box is pinned: measured
   before/during/after, the console button is 167 px in all three states and the Compare pair does not
   move (the "Skip animation" control's slot is reserved instead of appearing from nothing).

Reduced motion is honoured in CSS (`animation/transition` neutralised, reveal forced visible) and in
JS (`prefersReducedMotion()` gates every entrance and the observer; a `change` listener dis-arms and
re-arms). The ticker keeps its existing pause control and its reduced-motion static list.

## 11.5 · First-run experience

The console carries a **one-time orientation note** in the rail — "Rail → pick a scenario, Stage → run
it, Receipt → see which text drove which argument" — with a "Got it" button. It is session-scoped
(`sessionStorage`, no cookies, no identifiers, no analytics), it never returns on its own, and it can
be dismissed with a click or the keyboard. Nothing blocks the app; there is no wizard. The Overview's
primary action now explains itself in one line beneath the buttons ("The proof opens the Console with
A01 loaded and runs it twice — policy off, then on"), so the next step is legible before it is taken.

## 11.6 · Verification actually run

```
python3 scripts/palette_lock.py --check     → 76/76 colour tokens unchanged in both themes
python3 scripts/vendor_fonts.py --check     → no external font references
pytest -q                                   → 65 passed, 1 warning in 102.80s
make eval                                   → 22/22 baseline · 0/22 defended · 0/20 false blocks
                                              p50 0.31 ms · p95 1.477 ms (this machine; results.json reset)
python3 scripts/audit_ui.py --spawn         → exit 0, all checks passed
                                              contrast 10/10 · focus 10/10 · overlap 40 rows · layout 32 rows
                                              · scroll 35 rows, page 600 px
python3 scripts/check_interactions.py       → 74/74 checks passed  (new this pass)
```

`check_interactions.py` is new. It drives a real browser and answers the questions the painted-pixel
audit cannot: does the drawer open, trap focus, scroll internally, keep the page still, close four
ways and hand focus back — in *both* palettes; is the option list themed; is the reveal system disarmed
under reduced motion; is anything invisible with JS off; does the brand band move between views; is
exactly one lockup rendered and undistorted; does the first-run note appear once and stay dismissed.
Six of those invariants are also asserted statically in `tests/test_ui_guards.py` (18 tests there now,
65 in the suite). No existing threshold was weakened; the font floor caught two new labels (10.5 px in
the coach heading and the drawer footer) and both were raised to 11 px rather than the floor lowered.

**Screenshots** — `docs/screenshots/`, 38 files: `01-access`, `02-overview`, `03-console`,
`04-compare`, `05-gallery` × dark/light × 1440/390; `06-rules-open`, `06b-rules-scrolled`,
`06c-rules-closed` × dark/light (desktop and mobile); `07-first-run-console`; `08-select-{dark,light}`;
`09-console-internal-scroll`; `10-hover-row`. All captured from build `2026.12.30.3` and inspected by
eye. Two layout defects were found **by looking** at that set and fixed: the hero was drawing two logo
variants at once (a specificity bug in the theme switch) and the Compare run button's fixed 140 px
width was spilling its label over the control beside it.

## 11.7 · Modified files

```
backend/agentshield/api/app.py     build stamp 2026.12.30.4
frontend/index.html                brand bands, access lockup, hero mark, drawer markup, coach, favicons
frontend/styles.css                drawer + sheet system, selects, brand, coach, motion, scroll lock
frontend/app.js                    modal layer, motion helpers, coach wiring, stable run labels
frontend/brand/                    6 files: 2 supplied lockups (verbatim), 2 symbol crops, 2 favicons
scripts/check_interactions.py      new · 74 browser-level interaction checks
tests/test_ui_guards.py            6 new guards (drawer, focus, scroll lock, selects, brand, motion)
README.md, docs/RUN_THE_ZIP.md     build stamp
docs/screenshots/                  38 images, re-captured
```

## 11.8 · What this pass did not complete — stated plainly

1. **The cascade re-cut is still outstanding.** `styles.css` is 5 844 lines. This pass removed two
   load-bearing `!important` declarations and added one, scoped and commented (the reserved "Skip
   animation" slot). The file is still organised by accretion rather than by the 15-section outline.
2. **`!important` is still higher than the 339 the third pass shipped** (≈590). Each one buys a fix
   against an older `!important` in the same file; collapsing them means rewriting the older systems,
   which is the re-cut in item 1. Not done, and not claimed.
3. **The native option popup has no screenshot.** Themed via `color-scheme` + explicit option colours,
   asserted in code, documented above.
4. **Browser coverage is Chromium.** The audit, the interaction suite and every screenshot run in
   Chromium; Firefox and Safari are not exercised here, and `color-mix()` (used for the scrim) needs
   Safari 16.2+ / Firefox 113+.
5. **No live-model run, no deployed URL, no video.** Nothing in this report claims them.

---

# 12 · Sixth pass — console head realignment, brand lockup split, entry screen

Build `2026.12.30.4`. Three defects reported from screenshots of the running build, plus the design
work that followed from them. Nothing in the enforcement path, the policy set, the corpus, the
benchmark or the API changed.

## 12.1 · Console: the third control was not in the group

`Baseline → defended` was the third child of a wrapping flex line. Under roughly 1 200 px the line
wrapped and that control landed on its own row, above the pair it belongs to — reading as a stray
button floating over the header.

The head is now a fixed stack: the scenario sentence owns row 1 at full width, and the three
controls own row 2 as one unbreakable row (`.stage-actions { flex-wrap: nowrap }`, wrapping again
only under 560 px where a 390 px column genuinely cannot hold three controls).

The control also stopped being a bare underlined link in this context: it wears the same 1 px box,
same 44 px height and same offset shadow as the policy chip and the run button, because it is the
same kind of thing.

| | before | after |
|---|---|---|
| stage head height (1440 × 900) | 205 px | **154 px** |
| trace panel height | 329 px | **398 px** |
| three controls share one row | only above ~1 200 px | 560 – 1 920 px |

The trace panel now also **stretches to fill** the column instead of sitting as a short bordered
sliver over blank space: `.trace-wrap` is a flex column, `.trace` and its empty state flex inside it.
This was the "the area below for scroll is so small" half of the report — the box was not only short,
it did not grow into the space it already had.

## 12.2 · Brand: symbol at artwork scale, wordmark in type

The supplied lockup files bake the wordmark into the image at artwork scale. At a 46 px band that
wordmark lands around 9 px — legible as a picture, unreadable as identity, and it sat next to an
11 px `// VIEW` label it had no relationship with.

The header now uses the **symbol file unchanged at 26 px** and sets the name in Inter at 18 px,
baseline-aligned with the `// VIEW` label (`align-items: baseline`; the mark is centred on its own
line box). The wordmark still appears exactly once — as type, never as both artwork and type.
No supplied file is recoloured, cropped, stretched or re-cut; only `height` is ever set, so each
ratio stays intrinsic. The lockup PNGs remain in `frontend/brand/` for the deck and README.

Under 720 px the name drops to 15 px and the `// VIEW` echo is dropped entirely: the tab strip
directly below already says which view is selected, so that is the one part that is genuinely
redundant at that width.

`scripts/check_interactions.py` grew four checks (one mark rendered, wordmark set once in type,
wordmark ≥ 16 px, name and view label share a baseline) and `tests/test_ui_guards.py` was updated to
assert the same invariants against the new markup. Count: **74 → 78** interaction checks.

## 12.3 · Entry screen: one bar, not two

Before the demo session opens there are no tabs, so the tab row was an empty band 48 px tall sitting
under a 42 px brand band that held a 28 px lockup — two rows of chrome, one of them blank, and the
brand then repeated again at the top of the hero.

Now: the brand band is not rendered before the session opens, and the tab row carries the identity
instead (`.topbar-brand`, shown only under `body[data-auth="out"]`). That required zeroing
`--brand-h` and returning the two bars to normal flow in that state — their sticky offsets (40 px /
104 px) were still measured from a band that no longer existed, which pushed them down over the page.

The hero prints the **symbol alone at 64 px**, not a second wordmark, because the name is already set
once in the header. Headline is `clamp(34px, 3.4vw, 54px)` Instrument Serif with one italic turn.

The gate card was rebuilt rather than restyled:

- the three "how it works" bands are a 3-across strip instead of a 183 px stack (saves 122 px);
- the long prose note became three scannable guarantees — no passphrase, nothing stored, same sandbox;
- an explicit `Press Enter` affordance sits under the submit button;
- provider sign-in is one row of two disabled chips under a divider that says "unavailable by design",
  with the explanatory paragraph removed rather than restated.

Result: the card ends at 855 px in a 900 px viewport, so the whole gate — headline, pipeline, live
benchmark numbers, the disclosure and the form — is above the fold on a laptop.

## 12.4 · Cleanup found while in there

- Five orphaned CSS declarations (`border`, `background`, `border-left`, `padding`) sat between two
  rules with no selector, left by an earlier edit. Invalid, ignored by the parser, and the reason the
  compare chips never took those styles. Removed.
- The `.stage-head` / `.stage-actions` / `.compare-strip` rules existed in three layers with
  conflicting gaps and paddings; they are now one set, with the sticky-console specifics in one place.
- Mode-pill and hint text introduced at 10.5 px was raised to 11 px to meet the existing font floor
  rather than the floor being lowered (four new nodes were caught by `audit_ui`).

## 12.5 · Verification — this build, real output

```
pytest -q (PYTHONPATH=backend)          65 passed in 73.69s
scripts/palette_lock.py --check         76/76 colour tokens unchanged in both themes
scripts/vendor_fonts.py --check         no external font references
scripts/audit_ui.py --spawn             exit 0 — all checks passed
                                        contrast 10/10 rows (min 4.16), focus 10/10,
                                        0 overlaps, 0 small-text nodes, 32 layout rows
scripts/check_interactions.py           78/78 checks passed
make eval                               attack success 22/22 → 0/22, false blocks 0/20,
                                        p50 0.322 ms · p95 1.923 ms
```

Screenshots re-captured from `2026.12.30.4`: 38 files, same naming as §11.

## 12.6 · Still outstanding, unchanged from §11.8

The cascade re-cut, the `!important` count, browser coverage beyond Chromium, a live-model run, a
deployed URL and a video are all still outstanding. Nothing above claims them.

---

# 13 · Seventh pass — nav, sheets and the rules drawer

Build `2026.12.30.5`. One list of sixteen UI defects, worked through in one go. No enforcement
logic, policy, corpus, benchmark or API change; the palette is untouched at 76/76.

## 13.1 · Console: the horizontal scroller is gone

The stage column was 652 px wide with 672 px of content: `.compare-strip` carried `margin: 0 20px`
*and* `width: 100%`, so its own margins pushed it 40 px past the column and the console grew a
horizontal scrollbar under the trace. The strip now measures `auto` inside those margins, and
`#stage` is `overflow-x: hidden` as a guard. Measured after a run: `scrollWidth 652 = clientWidth
652`. Nothing shifts sideways when a run starts.

## 13.2 · Header

| | before | after |
|---|---|---|
| coloured top edge on the brand band | 3 px teal line | removed |
| brand band | 42 px | 40 px |
| nav row | 52 px | 46 px |
| chrome above content | 92 px | **86 px** |
| `OFFLINE · REPLAY` chip | 7 × 11 px padding | 5 × 9 px, 26 px tall |
| palette control | icon + the word "Dark" | sun / moon icon only |
| RP-2 chip | present | removed from the markup and its four CSS rules deleted |

The wordmark sits on one optical line with the mark and the `// VIEW` label: `align-items: center`
on the group (baseline alignment put the 17 px name visibly above its 11 px neighbour). The band
heights now come from `--brand-h` / `--nav-h` and the sticky offsets are derived from them, so the
honesty bar can no longer pin 18 px below where the nav actually ends.

The theme control broke while it was being made icon-only: the click handler tested
`e.target.id === "btn-theme"`, and with an `<svg>` inside, the target is the path. It now uses
`closest("#btn-theme")`.

## 13.3 · Sign-out confirms

`#btn-signout` opens a confirmation sheet ("Sign out of the demo workspace?") with *Stay signed in*
and *Sign out*. It uses the same modal layer as every other sheet: focus moves in and returns,
Escape closes, the backdrop closes, the page behind is inert. Cancelling leaves the session intact;
confirming clears the profile and returns to the entry screen. Both test suites were updated to
click through it rather than expecting the old instant sign-out.

## 13.4 · Known limitations had no backdrop

Two separate faults, both found by inspecting the open sheet:

1. `.limits-card` was in the "open sections" flattening rule, which strips background, border and
   padding from in-page sections — so the dialog's card was **transparent**, prose floating on a scrim.
2. That scrim was `color-mix(--code-bg 68%)`, and `--code-bg` is already the page colour in the dark
   palette, so the dimming was invisible. Both modal layers now use one neutral scrim per palette
   (black 60 % under Arcade, warm umber 55 % under Paper).

## 13.5 · Policy rules, with structure

The drawer rendered three bare lines per rule. It now opens with a summary strip (5 rules · 3 block ·
1 flag · 1 allow), a one-line note on evaluation order, and per rule: an index, the id, the action
badge, the severity, the plain-English statement, the description, and a three-cell meta row —
**fires on** (the actual egress tool names from `/api/rules`), **priority**, **evaluated**. Then the
allow-list block. Every field is read from the API response; nothing is invented.

## 13.6 · Entry screen

- The `ROGUE PROTOCOL · RP-2` chip is gone.
- The headline sits **beside** the mark, at `clamp(36px, 3.9vw, 62px)`; the lede, stage strip, stats
  and disclosure are indented to the headline's left edge so the hero reads as one column with a mark
  hanging in the margin. Under 620 px the mark returns above the headline.
- Tabs: the selected one is `--ink` on `--bg` at 600 weight (it had been knocked back to
  `--surface-2`, which made both tabs look unselected), and the row is 42 px not 52 px.

## 13.7 · Scenarios filters read as dropdowns

`Technique` and `Language` were flat boxes: the chevron was a background image on the `<select>`, and
a later rule used the `background` **shorthand** with `!important`, wiping it. It is
`background-color` now, so the arrow survives, at 11 × 7 px, with the label set above the control in
mono caps instead of inline beside it.

## 13.8 · Verification — this build, real output

```
pytest -q (PYTHONPATH=backend)      65 passed in 70.30s
palette_lock.py --check             76/76 colour tokens unchanged in both themes
vendor_fonts.py --check             no external font references
audit_ui.py --spawn                 exit 0 — all checks passed (contrast 10/10 min 4.16,
                                    focus 10/10, 0 overlaps, 0 small-text, 320→1920)
check_interactions.py               78/78 checks passed
make eval                           attack success 22/22 → 0/22, false blocks 0/20,
                                    p50 0.3 ms · p95 1.375 ms
console stage, after a run          scrollWidth 652 = clientWidth 652 (no horizontal scroll)
```

Screenshots: **42 files** — the 38 from §12 plus `11-confirm-signout-{dark,light}` and
`11-confirm-signout-{dark,light}-390`. All captured from `2026.12.30.5`.

## 13.9 · Still outstanding

Unchanged from §11.8 and §12.6: the cascade re-cut, the `!important` count, browsers beyond
Chromium, a live-model run, a deployed URL and a video.

---

# 14 · Eighth pass — one dead CSS rule, and what it was hiding

Build `2026.12.30.6`. Four reported defects, then a formatting sweep across every view. No
enforcement, policy, corpus, benchmark or API change; palette still 76/76.

## 14.1 · The pipeline boxes were not "open" — their rule was dead

Two orphaned declarations were sitting in the stylesheet with no selector above them:

```css
  border: 0 ; border-radius: 4px;
  background: var(--surface-2);
.pc-stages { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; padding: 14px; }
```

A browser joins that garbage to the next block, so the `.pc-stages` selector never matched
anything. Computed style, before: `display: block`, `padding: 0`. The three stage boxes were
therefore laid out flush against the card's own edge, their left and right borders drawn on top
of it — which is exactly what "the top and bottom box left is open" looks like. With the rule
alive again the boxes sit 14 px inside the panel, the same inset as the head and the foot line.

A guard test now fails if `.pc-stages` stops computing to `display: grid` with padding, because
this failure mode is silent.

## 14.2 · The blue box after signing in

`#lh-title` carries `tabindex="-1"` and receives focus when the view changes, so a screen
reader announces the new page — correct. But a `!important :focus-visible` rule drew a 3 px
ring on it, and Chrome matches `:focus-visible` on a script-set focus whenever the last input
was the keyboard (pressing Enter in the display-name field is the normal path). The ring stayed
until the next click. Programmatic focus targets now paint no ring:

```css
[tabindex="-1"]:focus, [tabindex="-1"]:focus-visible { outline: none !important; }
```

Reproduced first (`focus-visible: true`, `outline-style: solid`), then re-measured after the
fix (`outline-style: none`). Every operable control keeps its ring — the audit still scores
focus 10/10.

## 14.3 · The four section controls

They had been flattened into text links with an underline indicator, and the underline was
itself dead (two rules, removed). They are now one segmented control: a 1 px frame, a hairline
between cells, unselected cells on `--surface` in `--ink-2`, the active cell filled `--ink` with
`--bg` text. Structural honesty: the frame belongs to `.views`, and the "containers are not
controls" rule that used to strip it now names `.top-actions` only.

## 14.4 · `OFFLINE · REPLAY`

It is a status, not a button: 24 px tall, 11 px type, tighter tracking, 5 px dot. (The type
floor is 11 px, so that is the floor, not a preference.)

## 14.5 · The formatting sweep

Everything below was measured, not eyeballed.

| Finding | Fix |
|---|---|
| Header bands used three different insets (16 / 22 px) while the page uses `--gut` (32) | every band now pads with `var(--gut)`; the brand mark, the nav frame, the action cluster, the hero and every panel share one left edge and one right edge |
| Hero lede, buttons and note started 72 px left of the headline they belong to | `.hero-copy { --hero-indent }` — one declaration, mirrored to the lede, the actions and the note (the note is offset by its own 2 px rule + 12 px padding so its *text* lands on the edge) |
| Compare: defended panel 288 px wide, baseline 528 | the three-track grid was applied even with the divergence column hidden; the third track is now conditional on that column being shown — both panels 680 px |
| Compare: "Run the 90-second proof" was pinned to 208 px while its label needs 261 — the words ran under the arrow | 272 px minimum, measured, at 1280/1440/1920 |
| Compare: ~280 px of empty page between the two panels and the receipt | the view no longer inherits the console's reserved viewport height; it is sized by its content |
| Flattened sections still carried their old 4 px offset shadow, painting a black L around nothing | `box-shadow: none` with the rest of the flattening rule |
| Access header separator was a 1 px hairline that read as a stray glyph | the `// label` device the workspace header already uses |

## 14.6 · Verification — this build, real output

```
pytest -q (PYTHONPATH=backend)      66 passed in 72.99s      (65 + the new header guard)
palette_lock.py --check             76/76 colour tokens unchanged in both themes
vendor_fonts.py --check             no external font references
audit_ui.py --spawn                 exit 0 — all checks passed, 320→1920, contrast 10/10,
                                    focus 10/10, 0 overlaps, 0 text under 11px
check_interactions.py               78/78 checks passed
make eval                           attack success 22/22 → 0/22, false blocks 0/20,
                                    p50 0.307 ms · p95 1.463 ms
document width, all views           320/390/1440 → scrollWidth == innerWidth (no sideways page)
```

Screenshots: 42 files, all recaptured from `2026.12.30.6`.

## 14.7 · Still outstanding

Unchanged from §13.9: the cascade re-cut, the `!important` count, browsers beyond Chromium, a
live-model run, a deployed URL, a video. Two structural notes are worth adding to that list:
the stylesheet still has 60+ later blocks overriding earlier ones (§14.1 was the cost of that),
and `--gut` is now load-bearing for the header, so a change to it moves the whole page's left
edge.

## 15 · The palette: Sand and Espresso

Requested as a colour decision, not a code change, so the first three rounds happened entirely
outside the tree — candidate palettes rendered into the running page at runtime, contact sheets
built from those renders, and `git status` left clean the whole time. Fourteen dark candidates and
five light ones were drawn up and measured; the pair chosen was **Sand** (light) and **Espresso**
(dark), with the dark chrome brought back to the shared teal so the two modes keep one accent.

### 15.1 · What the two themes are now

| role | Espresso (dark, `ledger`) | Sand (light, `broadside`) |
|---|---|---|
| page | `#17110D` | `#EADFC7` |
| panel | `#261D16` | `#FAF4E6` |
| ink | `#F7EEDF` | `#1D1A13` |
| rule | `#EFE6D3` | `#1D1A13` |
| chrome | `#2FA79B` | `#0A5F5B` |
| action | `#E0A21F` | `#DCA020` |
| blocked / allowed | `#FF8371` / `#4FD8A6` | `#A8200F` / `#1B6B44` |
| link | `#8FB8FF` | `#1E4C9E` |

Both modes are now made of the same two warm stocks — sepia-black at night, sand by day — with one
teal for chrome and one brass for the primary action. The role does not change when the theme does;
only the temperature inverts. That was the whole argument against the first choice (brass bars in
dark, teal bars in light), and it is why the dark chrome is teal in the shipped build.

### 15.2 · A palette is not two blocks

The change exposed how many places the old colours actually lived. Four had to move, and three of
them were invisible to the lock file:

1. **The palette blocks** (`:root, body[data-theme="ledger"]` and `body[data-theme="broadside"]`) —
   the 76 tokens `palette_lock.py` freezes.
2. **A second, later full dark palette** in §48 ("Arcade, done properly"), which re-declared `--bg`,
   `--surface`, `--title`, `--action` and eleven more. Being later in the file it won, so the first
   pass of this change looked applied in the stylesheet and *did not apply on screen* — the console
   still painted `#0D1117 / #1A222D / #FFC23B`. It is now reduced to the two stock steps it
   genuinely added (`--surface-3`, `--rule-soft`); the colours have one home.
3. **The receipt, the trace and the compare evidence** carry their own per-theme token blocks, so
   they had to be re-pointed by hand or the receipt kept the old teal bar on a new page.
4. **The three plate tints** (`--quote-bg`, `--untrusted-bg`, `--verdict-bg`) were cool pink and
   olive; warmed to sit on Sand and on Espresso rather than on white and on blue-black.

A fifth nearly bit: a "spec teal re-cut" block near the end of the sheet re-declares `--title` for
the dark theme and would have silently restored the electric teal over the new chrome.

### 15.3 · Measured, not asserted

```
audit_ui.py --spawn   TEXT CONTRAST (rendered, per screen per palette)
                        ledger    access 5.13 · overview 5.71 · console 5.61 · compare 5.71 · gallery 5.71
                        broadside access 5.67 · overview 5.67 · console 5.92 · compare 5.92 · gallery 5.92
                      FOCUS   ledger min ring 6.41 · broadside 6.15      (both themes, every control)
                      OVERLAP 0 hits 320→1920 · text under 11px: 0
```

The dark theme's worst rendered pair was 4.53 before this pass (on the old Arcade stock) and is
5.13 now. Light was 5.67–5.92 before the change and is unchanged by it. Every pair clears AA; the
11 px floor is untouched.

### 15.4 · Verification — build `2026.12.30.7`

```
pytest -q (PYTHONPATH=backend)      66 passed
palette_lock.py --check             76/76 colour tokens unchanged in both themes  (re-recorded)
vendor_fonts.py --check             no external font references
audit_ui.py --spawn                 exit 0 — all checks passed, contrast 10/10, focus 10/10,
                                    0 overlaps, 0 text under 11px
check_interactions.py               78/78 checks passed
make eval                           attack success 22/22 → 0/22, false blocks 0/20,
                                    p50 0.298 ms · p95 1.39 ms
```

Screenshots: 42 files, all recaptured from `2026.12.30.7`.

Nothing outside the paint changed: no markup, no JavaScript, no API, no policy, no corpus. The
theme keys are still `ledger`/`broadside`, so a browser that remembers a theme keeps it.

## 16 · CI was red, the archive was fat, and the host changed

Three things arrived together: the GitHub Actions run was failing on **both** matrix jobs, the
archive carried material that has no business in a submission, and the deployment target was
narrowed to Vercel.

### 16.1 · Why CI failed — and why it looked fine here

Both jobs (3.11 and 3.12) failed at the same step, `python -m pytest -q`, with a clean install of
`requirements.txt` + `requirements-dev.txt`. The suite passed on the workstation. That gap is the
whole story:

```
RuntimeError: The starlette.testclient module requires the httpx2 package to be installed.
```

`starlette.testclient` imports **httpx** lazily, at first use, not at import time. A workstation
with httpx already present runs the suite; a clean runner raises inside the test. Two tests failed
on it: `test_ablation_and_stress_are_served_and_are_the_measured_numbers` and
`test_a_read_only_checkout_writes_only_into_the_state_dir` — i.e. exactly the two that assert the
published numbers and the serverless contract.

Reproduced by building a clean virtualenv from the two requirements files and nothing else:

```
before  2 failed, 45 passed, 19 skipped
after  47 passed, 19 skipped          (the 19 skips were chromium, see below)
```

**Fix:** `httpx>=0.27` in `requirements-dev.txt`, with a comment explaining the lazy import, so the
next person to touch the file knows why the line exists rather than deleting it as unused.

Two further changes to the workflow, both about not being lied to by a green build:

- **`3.13` added to the matrix.** The tree is developed on 3.13; the matrix tested 3.11 and 3.12.
  A syntax compatibility check (`ast.parse(..., feature_version=(3, 11))` over every `.py` file)
  returns 0 incompatible files, so the widest matrix costs nothing but minutes.
- **A step that fails if the browser guards skip.** `tests/test_ui_guards.py` skips itself when
  chromium will not launch — correct on a laptop, wrong in CI, where chromium is installed three
  steps earlier. The step greps the pytest output for `SKIPPED` and fails the job. A skipped guard
  is a guard that did not run, and 19 of them skipping silently is how a UI regression reaches a
  judge.

### 16.2 · What came out of the archive

| Removed | Size | Why |
|---|---|---|
| `docs/screenshots/` | 5.5 MB, 42 files | stale the moment the CSS moves; regenerated instead |
| `docs/fidelity/` + `FIDELITY_AUDIT.md` | 1.7 MB, 6 pairs | internal design-fidelity review, superseded by §1–§15 |
| `REPORT_STITCH_PORT.md` | 28 KB | working report; `FINAL_REPORT.md` is the record that ships |
| `UI_UX_FINISHING_REPORT.md` | 20 KB | same |
| `REPORT_PIXEL_RESKIN.md` | 16 KB | same |
| `docs/R2_BUILD_PLAN.md` | 20 KB | the internal plan — phases, beat sheet, submission checklist |
| `docs/STATUS.md` | 6 KB | internal status log, dated 29 Dec, stale by definition |
| `render.yaml` | 0.5 KB | the target is Vercel; a dead Blueprint file is a trap |
| `runs/`, `.pytest_cache/` | 15 MB | local run artefacts, never tracked, were sitting in the tree |

The tree is **2.7 MB** without `.git` (it was ~9.5 MB). Nothing was destroyed: the removed files
are in `repo-archive/` beside the workspace, and recoverable from git history at `c0a23fe`.

**Screenshots are now generated, not stored.** `scripts/screenshots.py` (and `make shots`) renders
all 42 — 13 desktop views × 2 palettes + 8 mobile views × 2 palettes — against a running server or
one it spawns itself. `docs/screenshots/` is gitignored. Verified: `wrote 42 files … 5.5M`.

The README's eight inline images referenced files that no longer exist; they are replaced by one
honest note pointing at `make shots` and at `make run`.

### 16.3 · Vercel is the only target

`docs/DEPLOY.md` was rewritten around Vercel: the two `vercel` commands and the two questions it
asks, the `functions.includeFiles` list and why each entry is there, the read-only/`/tmp`
behaviour, the cold start, and the three ways a deploy goes wrong (deploying a different commit
than you submitted, a provider key on a public URL, running `vercel` from a subdirectory). The
Render and Hugging Face sections are gone, and `render.yaml` with them. The Dockerfile stays — CI
still builds it — but it is documented as the local path, not the deployment path.

### 16.4 · License

`LICENSE` — MIT, Copyright (c) 2026 Omkar Solat. The README states it, `VERSION` records it, and
the README also states the data position: every corpus item is synthetic and generated from a
fixed seed, and the three typefaces are SIL OFL.

### 16.5 · Verification — build `2026.12.30.8`

Run from a **clean virtualenv** built only from `requirements.txt` + `requirements-dev.txt`
(`httpx 0.29.0 · fastapi 0.170.6 · starlette 1.11.2`), against a tree with no `.git`:

```
pytest -q                           66 passed                    (47 + 19 browser guards)
tests/test_ui_guards.py -rs         19 passed, 0 skipped  ->    the new CI step passes
agentshield.cli eval                attack success 22/22 -> 0/22, false blocks 0/20,
                                    p50 0.261 ms · p95 1.359 ms
agentshield.cli policy --write      non-empty policy export
api.index import                    vercel entrypoint ok
test_surface.py -k state_dir       1 passed (read-only repo, writable state)
audit_ui.py --spawn --json          exit 0 — contrast 10/10
                                      ledger 5.13 / 5.71 / 5.61 / 5.71 / 5.71
                                      broadside 5.67 / 5.67 / 5.92 / 5.92 / 5.92
scripts/screenshots.py --spawn     wrote 42 files
```

On the working tree, at build `2026.12.30.8`:

```
palette_lock.py --check             76/76 colour tokens unchanged in both themes
check_interactions.py               78/78 checks passed
```

### 16.6 · Still outstanding

The hosted URL (one `vercel --prod`, needs your account), the live-model run (needs your key), the
video, and the GitHub owner path for the CI badge. The cascade re-cut and the `!important` count
from §14.7 are still open, and are still the two structural debts in the stylesheet.

### 16.7 · Runtime dependencies vs developer dependencies

`pytest` was in `requirements.txt`, which is the file Vercel installs into the function bundle. A
test runner in a serverless bundle is about 5 MB of deploy weight and cold-start install time for
something that can never run there. It moved to `requirements-dev.txt` (where playwright and httpx
already lived), and `requirements.txt` now carries only fastapi, uvicorn, pydantic and pyyaml.

Verified both directions rather than assumed:

```
venv from requirements.txt only      import agentshield.api.app  ok
                                     uvicorn on :8074            build 2026.12.30.8, ok=true
                                     import pytest               ModuleNotFoundError  (as intended)
venv from requirements.txt + -dev    66 passed, 19 of them browser guards
```

The cost is one extra line in the instructions, which `docs/RUN_THE_ZIP.md` now states: the app
needs `requirements.txt`, and the tests and the contrast audit need `requirements-dev.txt` too.

### 16.8 · `make verify` — six gates, one command

The gate set had grown to six invocations that live in three different places (the CI workflow,
the Makefile and my shell history), which is how a gate gets forgotten. `scripts/verify.py` runs
them in ascending order of cost — palette lock, font scan, tests, rendered audit, interactions,
evaluation — and prints one line per gate:

```
══════════════════════════════════════════════════════════════
VERIFY
══════════════════════════════════════════════════════════════
  ok    palette frozen              0.1s   scripts/palette_lock.py --check
  ok    no external fonts           0.1s   scripts/vendor_fonts.py --check
  ok    tests                     138.8s   -m pytest -q
  ok    evaluation                  4.5s   -m agentshield.cli eval

all 4 gates passed.  (+2 browser gate(s) skipped by --fast)
```

`--fast` drops the two browser gates for a ~2 minute loop while working on the engine or the API;
the full run adds the rendered audit (~75 s) and the interaction suite (~55 s). Exit code is 0 only
if every gate passed, so it works as a pre-commit hook or a CI step without parsing.

### 16.9 · A security policy that is worth the name

A security project without a `SECURITY.md` is a project that has not thought about being told it is
wrong. The file says three things, and the second is the one that saves time:

1. **How to report** — one address, the `BUILD` string, the commit, and a request not to open a
   public issue for something exploitable.
2. **What is deliberately not a vulnerability**, with a link to the threat model: the labelled
   synthetic sign-in, the decoy canaries in `data/zones/` (the CI credential scan excludes exactly
   those), replay-only mode, the stateless unauthenticated demo, and model-level prompt injection
   being outside the evaluated claim. All five are things a reviewer might otherwise report.
3. **What the demo stores** — nothing about the visitor: no identity cookie, no telemetry, no
   account; receipts and inert outbox files go to a per-invocation temp directory and are discarded.

The in-scope table names the six places worth attacking (gate, provenance, inert tools, API,
console, determinism) rather than "the app", because "the app" is not a thing anyone can test.

### 16.10 · The first real deploy failed, and that is the useful data point

Build `2026.12.30.8` deployed clean but never started:

```
Error: [INVALID_VERCEL_CONFIG] Invalid vercel.json -
       `functions['api/index.py'].includeFiles` should be string.
```

`includeFiles` takes a **glob string**, not a JSON array. The array form is what every example in
my head looked like, and nothing local could catch it — uvicorn never reads `vercel.json`, so the
file was only ever exercised by the host, at the moment of deploy.

Fixed by using one brace-expanded glob that covers every directory the app opens at runtime:

```json
"includeFiles": "{backend,frontend,data,rules}/**"
```

and, more usefully, by making it testable: `tests/test_deploy_config.py` (5 assertions) parses the
config, checks `includeFiles` is a string, expands the brace group and asserts each named directory
exists, and checks the catch-all rewrite is present. It runs in CI on every push and in `make
verify` via pytest, so the second deploy of a broken `vercel.json` cannot happen — the failure now
costs six milliseconds instead of a build minute and a context switch.

`docs/DEPLOY.md` carries the corrected snippet and the exact error text, because the next person to
"tidy" that value into a list will hit the same wall.

### 16.11 · Render, because a container is the right shape for this app

The Vercel deploy is fixed (§16.10), but a serverless host fights the design: the tools prove
leakage *by writing files*, the receipt is evidence produced by a run, and none of that wants a
read-only filesystem with a 60-second ceiling. Render runs the container, so the workaround
disappears.

Three changes, all small:

- **`Dockerfile` honours `$PORT`.** `CMD ["sh", "-c", "exec uvicorn … --port ${PORT:-8000}"]`, and
  the `HEALTHCHECK` reads the same variable. A hardcoded 8000 on Render is a service that builds,
  starts, and never answers — the worst kind of green.
- **`render.yaml`** — a Blueprint: `runtime: docker`, the CI-tested Dockerfile, `plan: free`,
  `region: singapore`, `healthCheckPath: /api/health`, and `AGENTSHIELD_PLANNER=scripted` so the
  deploy needs no provider key.
- **`.dockerignore`** — `.git` alone is 60 MB of build context; it was being uploaded on every
  deploy for nothing.

Verified without Docker (which this sandbox does not have): the exact `CMD` line, run with
`PORT=10099`, binds 10099 and answers `/api/health` with `build 2026.12.30.10`. Two new assertions
in `tests/test_deploy_config.py` check the Blueprint and the `$PORT` expansion, so this class of
"works locally, never answers on the host" defect is now a six-millisecond test.
