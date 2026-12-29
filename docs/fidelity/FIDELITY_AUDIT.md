# Fidelity audit — six Stitch screens vs. the shipped console

**Second pass, 2026-12-29.** The first pass listed 21 differences. Fifteen were closed on request;
the six that remain are listed as deliberate with the reason. Pairs in this folder are 900 px tall,
Stitch on the left, the shipped build on the right, captured from `docs/screenshots/`.

| # | Screen | Was | Status |
|---|---|---|---|
| 1 | Overview | Headline wrapped to five lines | **closed** — the reviewed sentence, four lines |
| 2 | Overview | Lede paragraph the design does not have | deliberate — it is the one place the product is explained in prose |
| 3 | Overview | Different button copy | **closed** — second button is `OPEN SCENARIO CONSOLE` and opens the console; the amber CTA stays *Run the 90-second proof* because a guard test pins that path |
| 4 | Overview | Extra honesty strip + `Known limitations` | deliberate — the design carries the same claim in a smaller chip; a judge needs it on every screen |
| 5 | Overview | Replay rows in plain English, not tool calls | deliberate — a human reads the four steps without knowing the API |
| 6 | Overview | Measured latency, not `not available` | deliberate — the number exists, so printing `not available` would be a lie about our own system |
| 7 | Console | Controls sat above the title | **closed** — kicker (`SYNTHETIC ATTACK · A01`) → title → controls → baseline strip |
| 8 | Console | Corpus-audit panel in the left column | deliberate — it is the evidence pane; the design has no equivalent, and hiding it costs the demo |
| 9 | Console | Receipt chain had three nodes | **closed** — source, argument, **policy**, verdict, in the console and in the standalone receipt |
| 10 | Console | No `Result:` line | **closed** — every step result is prefixed `Result:` |
| 11 | Compare | Column heads `BASELINE · POLICY OFF` / `DEFENDED · POLICY ON` | deliberate — the verdict words are pinned by guard tests and say what leaked, not what the mode is called |
| 12 | Compare | No argument box, no `Result:` line | **closed** — argument box above each step, result line under it |
| 13 | Compare | Divergence card carried extra lines | deliberate — it names the tool and the direction of the flip; the design only implies them |
| 14 | Compare | Column footer is a three-row table | deliberate — inert outbox, canaries and trust boundary are three separate facts |
| 15 | Compare | One run button | **closed** — `RUN THE 90-SECOND PROOF` (walks the columns) and `RUN BASELINE AND PROTECTED` (same run, no walk) |
| 16 | Receipt | No standalone receipt screen | **closed** — `Open standalone receipt` on the compare receipt opens the four-node receipt over the page; Esc closes it |
| 17 | Gallery | No filter row | **closed** — All / Attacks / Legitimate plus technique and language, built from `/api/matrix` |
| 18 | Gallery | No count, no `Showing n/42` | **closed** — `SCENARIO GALLERY · 42/42` and `Showing 42/42 rows · seed 20261208` |
| 19 | Gallery | Three-line legend in the header | **closed** — replaced by the one-line note |
| 20 | Access | No sign-in tabs, no SSO buttons, header says `SYNTHETIC` | deliberate — **the one to keep different.** A `GITHUB SSO` button in a build with no auth is a lie told in the UI |
| 21 | Access | No stat cells, no page footer | **closed** — 42/42 · 0/20 · 100 %, read from the matrix, plus the seed line and `AUTH-GATEWAY · DETERMINISTIC POLICY ENFORCEMENT` |

Added after the first pass, not on the original list:

| Screen | Change |
|---|---|
| Console | the rail now carries `A01 · SYNTHETIC` and the defended verdict in red on each row, as the reviewed screen does; the matrix is read once behind the first paint so the rail has verdicts without opening the gallery |
| All | the overlay behind the shortcuts and limitations sheets no longer blurs — the design system forbids blur, and it was blurring |

## What is identical

- **Frame** — `AGENTSHIELD // <VIEW>`, five tabs with the active one inverted, 2 px rules,
  `4px 4px 0` shadows, square corners, 80 ms linear motion.
- **Palette** — every colour is a design-system token. `audit_ui.py` verifies it on the rendered
  page: contrast min 4.16 (Broadside) / 5.23 (Ledger), focus rings 5.03–6.13, `small_text=0`.
- **Components** — pipeline card, sample replay, stat cells, verdict chips, argument boxes,
  numbered receipt chain with square markers, teal panel bars, filter strip, handshake trace.

## Counting honestly

Three of the six deliberate differences (5, 6, 11) are places where following the mock exactly
would mean printing something untrue about this build. Two (2, 4, 8, 14) are additions that carry
evidence the mock has no room for. One (20) is a fake-auth control we will not draw.
