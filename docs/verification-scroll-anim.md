# Verification — scroll fix + animation pass

All 25 commits applied on top of `85d45c5` (remote latest).

## Scroll fix (verified)
- `html { scroll-behavior: auto }` — smooth-scroll removed, scroll-up no longer stuck
- `.insp-body` / `.rail-list` overscroll `contain → auto` — wheel chains to the document
- `html, body { overscroll-behavior-y: auto }` — document scrolls naturally

## Console empty-space fix (verified)
- `.insp-body` is now a flex column; `.insp-empty` fills and centres the column
  (440px void → filled, centred)
- `.trace-wrap` bottom padding trimmed 40px → 20px; trace sits flush

## Animations (verified)
- scroll-progress hairline (grows with scroll, reduced-motion guarded)
- live dot pulse, view-tab underline grow, card hover lift,
  proof cascade, receipt verdict stamp, empty-trace fade

## Gates
- palette frozen: ok
- no external fonts: ok
- evaluation: ok (22/22 → 0/22, false blocks 0/20)
- tests: 92 passed; 5 `test_ui_guards.py` failures are pre-existing on
  clean `85d45c5` (unrelated to this pass — confirmed by stashing)
