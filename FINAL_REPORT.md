# AgentShield — Final Report

**Build `2026.12.30.1`** · branch `main` · HEAD `f4ebe81`
Written 30 Dec 2026 from this workspace. Every number below was produced by a command that
actually ran; nothing is estimated. Where something was not done, §9 says so.

This document covers **both passes** as one story:

- **Part I — the scroll and overlap fix** (the build the owners screenshotted was broken).
- **Part II — the UI/UX transformation** (palette frozen, access-first flow, new type and shape).
- **Part III — the additional design direction** (gate ticker, Instrument Serif, navigation).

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
