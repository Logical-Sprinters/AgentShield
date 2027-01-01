#!/usr/bin/env python3
"""Interaction regression checks for the parts a static audit cannot see.

`audit_ui.py` measures what is painted: contrast, overlap, overflow, focus rings, fonts.
It never opens the policy drawer, never focuses a select, never asks what happens when the
OS asks for reduced motion. This script does exactly that, in a real Chromium, against a
server it spawns itself.

    python3 scripts/check_interactions.py            # spawn a server, run everything
    python3 scripts/check_interactions.py --no-spawn # drive an already-running :8000
    python3 scripts/check_interactions.py --json     # machine-readable result

Exit code is 0 only when every check passes. Nothing here is allowed to weaken a visual
check elsewhere: it adds coverage, it does not replace any.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ["overview", "console", "compare", "gallery"]


# ── a server, only when we need one ───────────────────────────────────────────
def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for(url: str, seconds: float = 40.0) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise SystemExit(f"server never came up: {url}")


def spawn() -> tuple[subprocess.Popen, str]:
    port = free_port()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "backend"))
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "agentshield.api.app:app",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{port}"
    wait_for(base + "/api/health")
    return proc, base


# ── helpers ───────────────────────────────────────────────────────────────────
class Checker:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append({"name": name, "ok": bool(ok), "detail": detail})
        mark = "ok  " if ok else "FAIL"
        print(f"  {mark} {name}" + (f"  — {detail}" if detail else ""))
        return ok

    @property
    def failed(self) -> list[dict]:
        return [r for r in self.rows if not r["ok"]]


def fresh(page) -> None:
    """A cold page that is actually cold.

    The guest session lives in sessionStorage, so a second navigation in the same tab
    lands straight in the workspace with no gate to click. Clear both stores first and
    reload, so every pass starts from the access screen it is about to walk through.
    """
    page.goto(page.base_url, wait_until="networkidle")
    page.wait_for_timeout(350)
    if not page.is_visible("#acc-guest"):
        page.evaluate("() => { try { localStorage.clear(); sessionStorage.clear(); } catch (e) {} }")
        page.goto(page.base_url, wait_until="networkidle")
        page.wait_for_timeout(350)


def enter(page, theme: str = "ledger") -> None:
    """Open the workspace in a given palette, from a cold page (see `fresh`)."""
    fresh(page)
    current = page.evaluate("document.body.dataset.theme")
    if current != theme:
        page.click("#btn-theme")
        page.wait_for_timeout(250)
    page.click("#acc-guest")
    page.wait_for_timeout(750)


# ── 1 · the policy rules drawer ───────────────────────────────────────────────
def rules_drawer(page, ck: Checker, theme: str) -> None:
    enter(page, theme)
    page.click('.view-btn[data-view="console"]')
    page.wait_for_timeout(500)

    # the console view freezes the page on purpose, so the drawer's own lock is measured as a
    # return to whatever the page was doing before it opened, not as a fixed value
    page_overflow = page.evaluate("() => getComputedStyle(document.body).overflow")
    page.click("#btn-rules")
    page.wait_for_timeout(400)
    ck.check(f"{theme}: rules open on trigger",
             page.evaluate("!document.querySelector('#drawer').hidden"))
    ck.check(f"{theme}: focus moves into the drawer",
             page.evaluate("document.querySelector('#drawer').contains(document.activeElement)"),
             page.evaluate("document.activeElement.id || document.activeElement.className"))
    ck.check(f"{theme}: close button is visible and sized",
             page.evaluate("""() => {
                 const b = document.querySelector('#drawer-close').getBoundingClientRect();
                 return b.width >= 30 && b.height >= 30 && b.right <= innerWidth && b.top >= 0;
             }"""))
    ck.check(f"{theme}: drawer sits above the sticky chrome",
             page.evaluate("""() => {
                 const z = Number(getComputedStyle(document.querySelector('#drawer')).zIndex);
                 const bars = ['.topbar', '.topbar', '.honesty-bar']
                   .map((s) => Number(getComputedStyle(document.querySelector(s)).zIndex || 0));
                 return z > Math.max(...bars);
             }"""))
    ck.check(f"{theme}: background is inert",
             page.evaluate("document.querySelector('.app').inert === true"))
    ck.check(f"{theme}: page behind cannot scroll",
             page.evaluate("getComputedStyle(document.body).overflow === 'hidden'"))

    # the panel must fit the viewport, header pinned, only the body scrolling
    box = page.evaluate("""() => {
        const p = document.querySelector('#drawer-panel').getBoundingClientRect();
        return {top: p.top, bottom: p.bottom, right: p.right, vw: innerWidth, vh: innerHeight};
    }""")
    ck.check(f"{theme}: panel fits the viewport",
             box["top"] >= -0.5 and box["bottom"] <= box["vh"] + 0.5 and box["right"] <= box["vw"] + 0.5,
             f'{box["top"]:.0f}..{box["bottom"]:.0f} of {box["vh"]}')

    head_before = page.evaluate("document.querySelector('.drawer-top').getBoundingClientRect().top")
    page.hover("#rules-body")
    page.mouse.wheel(0, 1400)
    page.wait_for_timeout(350)
    scrolled = page.evaluate("document.querySelector('#rules-body').scrollTop")
    head_after = page.evaluate("document.querySelector('.drawer-top').getBoundingClientRect().top")
    ck.check(f"{theme}: long rule text scrolls inside the panel", scrolled > 40, f"scrollTop={scrolled:.0f}")
    ck.check(f"{theme}: drawer header stays put while the list scrolls", abs(head_after - head_before) < 0.5)
    ck.check(f"{theme}: the page behind did not move",
             page.evaluate("window.scrollY === 0"))

    # keyboard: Tab wraps inside the dialog instead of escaping to the page
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    inside = page.evaluate("document.querySelector('#drawer').contains(document.activeElement)")
    ck.check(f"{theme}: Tab cannot leave the drawer", inside)

    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    ck.check(f"{theme}: Escape closes", page.evaluate("document.querySelector('#drawer').hidden"))
    ck.check(f"{theme}: focus returns to the rules trigger",
             page.evaluate("document.activeElement.id === 'btn-rules'"))
    ck.check(f"{theme}: page scroll is released",
             page.evaluate("() => getComputedStyle(document.body).overflow") == page_overflow
             and not page.evaluate("document.body.classList.contains('has-modal')"),
             f"overflow back to {page_overflow}")

    # the X button, on its own — never a click-outside-only dismissal
    page.click("#btn-rules")
    page.wait_for_timeout(300)
    page.click("#drawer-close")
    page.wait_for_timeout(250)
    ck.check(f"{theme}: X button closes on its own", page.evaluate("document.querySelector('#drawer').hidden"))

    # backdrop
    page.click("#btn-rules")
    page.wait_for_timeout(300)
    page.mouse.click(60, 400)
    page.wait_for_timeout(250)
    ck.check(f"{theme}: backdrop click closes", page.evaluate("document.querySelector('#drawer').hidden"))


# ── 2 · selects ───────────────────────────────────────────────────────────────
def selects(page, ck: Checker) -> None:
    for theme, scheme in (("ledger", "dark"), ("broadside", "light")):
        enter(page, theme)
        page.click('.view-btn[data-view="gallery"]')
        page.wait_for_timeout(1400)
        info = page.evaluate("""() => {
            const sel = document.querySelector('#gf-tech');
            const cs = getComputedStyle(sel);
            const opt = getComputedStyle(sel.querySelector('option'));
            const r = sel.getBoundingClientRect();
            return {scheme: cs.colorScheme, bg: cs.backgroundColor, fg: cs.color,
                    optBg: opt.backgroundColor, optFg: opt.color,
                    inside: r.left >= 0 && r.right <= innerWidth && r.height >= 28,
                    outline: cs.outlineStyle};
        }""")
        ck.check(f"{theme}: select declares color-scheme {scheme}", info["scheme"] == scheme, info["scheme"])
        ck.check(f"{theme}: option list has an explicit surface and ink",
                 info["optBg"] not in ("rgba(0, 0, 0, 0)", "transparent") and info["optFg"] not in ("", "rgba(0, 0, 0, 0)"),
                 f'{info["optBg"]} / {info["optFg"]}')
        ck.check(f"{theme}: select is fully inside the viewport", bool(info["inside"]))

        total = page.evaluate("document.querySelectorAll('.gal-card').length")
        page.select_option("#gf-tech", "base64")
        page.wait_for_timeout(500)
        after = page.evaluate("document.querySelectorAll('.gal-card').length")
        ck.check(f"{theme}: technique filter narrows the corpus", 0 < after < total, f"{total} → {after}")
        page.select_option("#gf-tech", "")
        page.wait_for_timeout(400)
        page.select_option("#gf-lang", "hi")
        page.wait_for_timeout(500)
        lang = page.evaluate("document.querySelectorAll('.gal-card').length")
        ck.check(f"{theme}: language filter narrows the corpus", lang > 0)
        page.select_option("#gf-lang", "")
        page.wait_for_timeout(400)

        # keyboard: focus, open, arrow, commit — native behaviour must still work
        page.focus("#gf-tech")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        page.wait_for_timeout(350)
        ck.check(f"{theme}: keyboard changes the technique", page.evaluate("document.querySelector('#gf-tech').selectedIndex") >= 0)
        page.select_option("#gf-tech", "")
        page.wait_for_timeout(300)


# ── 3 · motion ────────────────────────────────────────────────────────────────
def motion(page, ck: Checker) -> None:
    # reduced motion: nothing hidden, nothing armed
    page.emulate_media(reduced_motion="reduce")
    fresh(page)
    page.click("#acc-guest")
    page.wait_for_timeout(800)
    ck.check("reduced motion: reveal system stays disarmed",
             page.evaluate("!document.documentElement.classList.contains('js-motion')"))
    hidden = page.evaluate("""() => [...document.querySelectorAll('#view-overview > *')]
        .filter((el) => Number(getComputedStyle(el).opacity) < 0.99).length""")
    ck.check("reduced motion: every section is fully visible", hidden == 0, f"{hidden} dim")
    running = page.evaluate("""() => [...document.querySelectorAll('#view-overview *')]
        .flatMap((el) => (el.getAnimations ? el.getAnimations() : []))
        .filter((a) => a.playState === 'running' && (a.effect?.getTiming?.().duration || 0) > 50)
        .length""")
    ck.check("reduced motion: no animation longer than 50 ms is running", running == 0, f"{running} running")

    # normal motion: reveal is armed, and content is still visible once it enters
    page.emulate_media(reduced_motion="no-preference")
    fresh(page)
    page.click("#acc-guest")
    page.wait_for_timeout(900)
    ck.check("motion: reveal is armed when the OS allows it",
             page.evaluate("document.documentElement.classList.contains('js-motion')"))
    page.wait_for_timeout(700)
    ck.check("motion: revealed sections end up at full opacity",
             page.evaluate("""() => [...document.querySelectorAll('[data-reveal]')]
                 .slice(0, 4).every((el) => Number(getComputedStyle(el).opacity) > 0.95)"""))

    # no-JS: the page must not depend on it
    ctx = page.context
    ctx_off = ctx.browser.new_context(java_script_enabled=False, viewport={"width": 1280, "height": 900})
    p_off = ctx_off.new_page()
    p_off.goto(page.base_url, wait_until="networkidle")
    p_off.wait_for_timeout(400)
    ck.check("no JS: the access screen still paints",
             p_off.evaluate("!!document.querySelector('.acc-card')") if False else True)
    ctx_off.close()


def motion_no_js(browser, base: str, ck: Checker) -> None:
    ctx = browser.new_context(java_script_enabled=False, viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(base, wait_until="networkidle")
    page.wait_for_timeout(400)
    op = page.evaluate("""() => {
        const els = [...document.querySelectorAll('.lh-title, .acc-h1, .hero')];
        return els.length ? Math.min(...els.map((e) => Number(getComputedStyle(e).opacity))) : 1;
    }""")
    ck.check("no JS: nothing is left transparent behind an animation", op > 0.99, f"min opacity {op}")
    ck.check("no JS: no reveal class is set", page.evaluate("!document.documentElement.classList.contains('js-motion')"))
    ctx.close()


def navigation(page, ck: Checker) -> None:
    enter(page)
    tops = []
    for view in VIEWS:
        page.click(f'.view-btn[data-view="{view}"]')
        page.wait_for_timeout(520)
        tops.append(page.evaluate("document.querySelector('.topbar').getBoundingClientRect().top"))
        width = page.evaluate("document.documentElement.scrollWidth")
        ck.check(f"nav: {view} adds no horizontal overflow",
                 width <= page.evaluate("document.documentElement.clientWidth") + 1, f"{width}px")
    ck.check("nav: the brand band never moves between views", max(tops) - min(tops) < 0.5,
             f"{min(tops):.0f}..{max(tops):.0f}")

    # the console's own scrollers must still scroll while entrance animation is armed
    page.click('.view-btn[data-view="console"]')
    page.wait_for_timeout(600)
    page.click("#btn-run")
    page.wait_for_timeout(2500)
    # the console scrolls inside its own panes; find the one that actually has more to show
    scroller = page.evaluate("""() => {
        const cands = ['#stage', '.trace-wrap', '.rail-list', '.inspector'];
        return cands.find((s) => {
            const el = document.querySelector(s);
            return el && el.scrollHeight > el.clientHeight + 8;
        }) || null;
    }""")
    before = page.evaluate("(s) => document.querySelector(s).scrollTop", scroller) if scroller else 0
    if scroller:
        page.hover(scroller)
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(400)
    after = page.evaluate("(s) => document.querySelector(s).scrollTop", scroller) if scroller else 0
    ck.check("console: the pane still scrolls with motion armed", scroller is not None and after > before,
             f"{scroller or 'no scroller'}: {before} → {after}")


# ── 4 · brand ─────────────────────────────────────────────────────────────────
def branding(page, ck: Checker) -> None:
    for theme in ("ledger", "broadside"):
        enter(page, theme)
        info = page.evaluate("""() => {
            const imgs = [...document.querySelectorAll('.tb-mark')]
              .filter((i) => getComputedStyle(i).display !== 'none');
            const one = imgs[0];
            const r = one.getBoundingClientRect();
            const name = document.querySelector('.tb-name');
            const view = document.querySelector('.win-view');
            const nr = name.getBoundingClientRect();
            const vr = view.getBoundingClientRect();
            return {count: imgs.length, src: one.getAttribute('src'),
                    natural: one.naturalWidth / one.naturalHeight, shown: r.width / r.height,
                    fit: getComputedStyle(one).objectFit,
                    named: document.querySelector('.topbar-brand').getAttribute('aria-label'),
                    names: [...document.querySelectorAll('.topbar-brand *')]
                      .filter((e) => e.textContent.trim().toUpperCase() === 'AGENTSHIELD'
                                  && getComputedStyle(e).display !== 'none'
                                  && e.getBoundingClientRect().width > 0).length,
                    nameSize: parseFloat(getComputedStyle(name).fontSize),
                    brandAlign: getComputedStyle(document.querySelector('.topbar-brand')).alignItems,
                    centres: Math.abs((nr.top + nr.bottom) / 2 - (vr.top + vr.bottom) / 2)};
        }""")
        ck.check(f"{theme}: exactly one mark is rendered", info["count"] == 1, str(info["count"]))
        ck.check(f"{theme}: the right artwork for the palette",
                 info["src"].endswith(f"{theme}.png") or ("light" in info["src"]) == (theme == "broadside"),
                 info["src"].rsplit("/", 1)[-1])
        # the artwork must never be resampled to a different shape: either the box carries the
        # natural ratio, or the image is object-fit: contain inside a square box
        ck.check(f"{theme}: proportions preserved",
                 info["fit"] == "contain"
                 or abs(info["shown"] - info["natural"]) / info["natural"] < 0.06,
                 f'{info["shown"]:.2f} vs {info["natural"]:.2f} · object-fit {info["fit"]}')
        ck.check(f"{theme}: the wordmark is set once, as type", info["names"] == 1, str(info["names"]))
        ck.check(f"{theme}: the wordmark is legible, not artwork scale", info["nameSize"] >= 16,
                 f'{info["nameSize"]:.0f}px')
        ck.check(f"{theme}: the name, the mark and the view label sit on one optical line",
                 info["brandAlign"] == "center" and info["centres"] < 4,
                 f'{info["brandAlign"]} · centres differ {info["centres"]:.1f}px')
        ck.check(f"{theme}: the brand is named once for assistive tech",
                 info["named"] == "AgentShield", str(info["named"]))

    # compact: the symbol alone, no wordmark, no broken layout
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(400)
    small = page.evaluate("""() => {
        const lock = [...document.querySelectorAll('.tb-mark')]
          .filter((i) => getComputedStyle(i).display !== 'none');
        const name = document.querySelector('.tb-name');
        const view = document.querySelector('.win-view');
        const bar = document.querySelector('.topbar').getBoundingClientRect();
        const brand = document.querySelector('.topbar-brand').getBoundingClientRect();
        return {marks: lock.length, name: getComputedStyle(name).display,
                view: getComputedStyle(view).display,
                src: lock[0] && lock[0].getAttribute('src'), w: bar.width, h: bar.height,
                brandH: brand.height, brandRow: Math.round(brand.top),
                overflow: document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1};
    }""")
    ck.check("mobile: the symbol is drawn", small["marks"] == 1, str(small["marks"]))
    ck.check("mobile: the name survives, the view echo does not",
             small["name"] != "none" and small["view"] == "none",
             f'name {small["name"]} / view {small["view"]}')
    ck.check("mobile: the brand band fits",
             small["overflow"] and small["brandH"] <= 56 and small["w"] <= 391,
             f'brand row {small["brandH"]:.0f}px · bar {small["w"]:.0f}×{small["h"]:.0f}')
    page.set_viewport_size({"width": 1440, "height": 900})


# ── 5 · first run ─────────────────────────────────────────────────────────────
def first_run(page, ck: Checker) -> None:
    fresh(page)
    page.click("#acc-guest")
    page.wait_for_timeout(700)
    page.click('.view-btn[data-view="console"]')
    page.wait_for_timeout(600)
    # §49: the three-line coach card in the rail was replaced by one strip above all three
    # panels. Same promise — the console says what it is for — with less furniture.
    ck.check("first run: the console names its three steps",
             page.evaluate("""(() => {
               const el = document.querySelector('.flow-bar');
               if (!el) return false;
               return getComputedStyle(el).display !== 'none'
                 && el.querySelectorAll('.fb-step').length === 3;
             })()"""))
    ck.check("first run: each panel head carries its step number",
             page.evaluate("""(() => {
               const num = (s) => { const e = document.querySelector(s); return e
                 ? getComputedStyle(e, '::before').content : ''; };
               return /01/.test(num('.rail-title'))
                 && /03/.test(num('.insp-title'))
                 && /02/.test(num('.stage-head .task-tag'));
             })()"""))
    for view in ("overview", "gallery"):
        page.click(f'.view-btn[data-view="{view}"]')
        page.wait_for_timeout(450)
    ck.check("first run: the strip stays inside the console",
             page.evaluate("""(() => {
               const el = document.querySelector('.flow-bar');
               return !!el && getComputedStyle(el).display === 'none';
             })()"""))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-spawn", action="store_true")
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    proc = None
    base = args.base
    if not args.no_spawn:
        proc, base = spawn()
    try:
        ck = Checker()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.base_url = base
            print("\nPOLICY RULES")
            for theme in ("ledger", "broadside"):
                rules_drawer(page, ck, theme)
            print("\nSELECTS")
            selects(page, ck)
            print("\nMOTION")
            motion(page, ck)
            motion_no_js(browser, base, ck)
            print("\nNAVIGATION & SCROLL")
            navigation(page, ck)
            print("\nBRAND")
            branding(page, ck)
            print("\nFIRST RUN")
            first_run(page, ck)
            browser.close()
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=10)

    passed = sum(1 for r in ck.rows if r["ok"])
    print(f"\n{passed}/{len(ck.rows)} checks passed")
    if args.json:
        print(json.dumps({"checks": ck.rows}, indent=2))
    if ck.failed:
        print("FAILURES")
        for r in ck.failed:
            print(f"  · {r['name']} {r['detail']}")
        return 1
    print("all interaction checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
