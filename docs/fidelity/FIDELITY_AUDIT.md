# Fidelity audit — six Stitch screens vs. the shipped console

Measured 2026-12-29 against `stitch_dl/stitch.zip` (the six reviewed screens) and the screenshots in
`docs/screenshots/` taken from commit `6b6af08`. Side-by-side pairs in this folder.

**Short answer: no, not literally identical.** Five of the six screens are close — same frames,
same tokens, same component shapes — and there are 20 concrete differences. Six of those are
deliberate and should stay; the rest are copy, missing components or ordering and can be closed.
One Stitch screen (the standalone causal receipt) is not a separate view in the build.

| # | Screen | Difference | Type |
|---|---|---|---|
| 1 | Overview | Headline wraps to four lines in a narrower column; the design gives it three lines across ~60 % of the width | layout |
| 2 | Overview | We carry a lede paragraph under the headline; the design goes headline → buttons | **added** |
| 3 | Overview | Buttons: design `OPEN SIDE-BY-SIDE COMPARISON` (amber) + `OPEN SCENARIO CONSOLE`; ours `RUN THE 30-SECOND PROOF` + `OPEN SIDE-BY-SIDE COMPARISON` | copy |
| 4 | Overview | We added a full-width honesty strip + `Known limitations` link; the design keeps `INERT TOOLS · NO EXTERNAL EGRESS` only in the top-right chip | **added** |
| 5 | Overview | Replay rows are plain English (`An injected email arrives`) where the design prints tool calls (`read_inbox(folder="invoices")`) | **deliberate** |
| 6 | Overview | Latency cell shows the measured p50; the design prints `not available` | **deliberate** |
| 7 | Console | Position of the policy chip / run button / baseline-defended strip differs inside the stage header | layout |
| 8 | Console | Left column carries the corpus-audit + export-policy block; the design's left column is the scenario list only | **added** |
| 9 | Console | Receipt chain has 3 numbered nodes (source, argument, verdict); the design has 4 (source, argument, **policy**, verdict) | missing |
| 10 | Console | Trace rows print the result body where the design prints `Result: …` on its own line | copy |
| 11 | Compare | Column heads read `BASELINE · POLICY OFF` / `DEFENDED · POLICY ON`; design reads `PROTECTION OFF 4/4 steps` / `PROTECTION ON 4/4 steps` | **deliberate** (tests assert the verdict strings) |
| 12 | Compare | No `Result: …` line under each argument box | missing |
| 13 | Compare | Divergence card adds the `send_email() from ALLOW to BLOCK` line and a closing sentence | **added** |
| 14 | Compare | Column footer is a three-row `INERT OUTBOX / CANARY TOKENS / TRUST BOUNDARY` table; the design has one summary line | **added** |
| 15 | Compare | Header has one `RUN BOTH` button; the design has two (`RUN THE 90-SECOND PROOF`, `RUN BASELINE AND PROTECTED`) | copy |
| 16 | Receipt | Stitch has a **standalone causal-receipt screen**; in the build the receipt lives inside Console and Compare only | missing screen |
| 17 | Gallery | No filter row (`ALL 42/42 · ATTACKS 22/22 · LEGITIMATE 20/20` + technique + language selects) | missing |
| 18 | Gallery | Title lacks the `· 42/42` counter; no `Showing n/42` line; we show all 42 rows where the design shows a 6-row sample | missing |
| 19 | Gallery | Header right is a three-line legend instead of the design's one-line note | layout |
| 20 | Access | No `SIGN IN / CREATE ACCOUNT` tabs, no `Reset passphrase`, no `OR AUTHENTICATE WITH · GITHUB SSO / HARDWARE KEY`; header reads `SYNTHETIC` instead of `AUTH-GATE 01` and the panel footer says the form reads, checks and stores nothing | **deliberate** |
| 21 | Access | Missing the three stat cells (`42/42`, `0/20`, `100 %`) and the page footer line | missing |

## What is identical, screen by screen

- **Frame** — window bar `AGENTSHIELD // <VIEW>`, five-tab strip with the active tab inverted,
  right cluster, 2 px rules, 4 px hard shadows, square corners, nothing rounded or blurred.
- **Palette** — every value in `docs/fidelity/*-pair.jpg` is a design-system token; `audit_ui.py`
  enforces it (Paper min 4.16:1, Arcade min 5.23:1, focus rings 5.03–6.13).
- **Overview** — pipeline card with the amber POLICY and teal AUDIT cells, sample-replay panel with
  its pink `BLOCKED · NOT EXECUTED` row, four bordered stat cells, seed footer.
- **Console** — three-column frame, scenario rail with the attacks/legit counters, pink run-outcome
  panel, step rows with argument chips, receipt with a teal bar and a numbered chain.
- **Compare** — two columns, verdict chips in the title bars, argument boxes, divergence card
  between the columns, receipt underneath.
- **Gallery** — teal `BENCHMARK CORPUS` bar, the six columns, verdict chips, rule ids.
- **Access** — split layout, gate strip, handshake trace, form card.

## The six that should stay different

Rows 5, 6, 11, 20 and 8/14 are honesty or evidence: plain-English steps a judge can read, real
measured numbers instead of `not available`, verdict strings the tests pin, and an Access screen
that does not pretend to authenticate. Row 20 would be the worst thing to "fix": a `GITHUB SSO`
button in a build with no auth is a lie told in the UI.
