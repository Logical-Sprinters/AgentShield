"""Rendered UI audit: text contrast, focus indicators, legibility floor, overflow.

Reads computed styles out of real Chromium rather than reasoning about the palette on
paper — a token can be right while a rule that overrides it is wrong.

    python scripts/audit_ui.py                  # audits a server already on :8000
    python scripts/audit_ui.py --spawn          # starts its own uvicorn first
    python scripts/audit_ui.py --json out.json  # machine-readable results

Exit code is 1 if any threshold fails, so it can gate CI.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Access is the front door now: it is measured before demo entry, and the four
# workspace views are measured behind it. Every loop below enters and leaves the
# demo session the way a visitor does, so nothing is asserted against a hidden DOM.
VIEWS = ["overview", "console", "compare", "gallery"]
GATE = "access"
THEMES = ["ledger", "broadside"]
WIDTHS = [320, 360, 390, 768, 1024, 1280, 1440, 1920]

MIN_TEXT = 4.5          # WCAG 1.4.3 normal text
MIN_LARGE = 3.0         # WCAG 1.4.3 large text
MIN_FOCUS = 3.0         # WCAG 1.4.11 non-text contrast / 2.4.13 focus appearance
MIN_FONT_PX = 11.0

# ── colour maths (sRGB, relative luminance per WCAG 2.x) ─────────────────────

JS_CONTRAST = r"""
(() => {
  const parse = (c) => {
    const m = c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(",").map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lum = ({ r, g, b }) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => {
    const l1 = lum(a), l2 = lum(b);
    return l1 > l2 ? (l1 + 0.05) / (l2 + 0.05) : (l2 + 0.05) / (l1 + 0.05);
  };
  const blend = (fg, bg) => ({
    r: fg.r * fg.a + bg.r * (1 - fg.a),
    g: fg.g * fg.a + bg.g * (1 - fg.a),
    b: fg.b * fg.a + bg.b * (1 - fg.a),
    a: 1,
  });
  const bgOf = (el) => {
    let node = el, acc = null;
    while (node && node !== document.documentElement.parentNode) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && c.a > 0) { acc = acc ? blend(acc, c) : c; if (acc.a >= 0.999) return acc; }
      node = node.parentElement;
    }
    return acc || { r: 255, g: 255, b: 255, a: 1 };
  };
  window.__c = { parse, lum, ratio, blend, bgOf };
})()
"""

JS_TEXT = r"""
() => {
  const { parse, ratio, bgOf } = window.__c;
  const out = [];
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const text = n.textContent.trim();
    if (!text) continue;
    const el = n.parentElement;
    if (!el || seen.has(el)) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || el.closest("[hidden]")) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.bottom < 0 || r.top > innerHeight * 6) continue;   // off the rendered page
    seen.add(el);
    const fg = parse(cs.color);
    const bg = bgOf(el);
    const size = parseFloat(cs.fontSize);
    const weight = parseInt(cs.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const cr = fg.a < 1 ? ratio(window.__c.blend(fg, bg), bg) : ratio(fg, bg);
    out.push({
      sel: (el.tagName.toLowerCase() +
            (el.id ? "#" + el.id : "") +
            (typeof el.className === "string" && el.className
              ? "." + el.className.split(/\s+/).filter(Boolean).slice(0, 2).join(".") : "")),
      text: text.slice(0, 46),
      size, large, ratio: Math.round(cr * 100) / 100,
      color: cs.color, bg: `rgb(${Math.round(bg.r)}, ${Math.round(bg.g)}, ${Math.round(bg.b)})`,
      min: large ? 3.0 : 4.5,
    });
  }
  return out;
}
"""

JS_FOCUS_CURRENT = r"""
() => {
  const { parse, ratio, bgOf, blend } = window.__c;
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const cs = getComputedStyle(el);
  const width = parseFloat(cs.outlineWidth) || 0;
  const style = cs.outlineStyle;
  const oc = parse(cs.outlineColor);
  // the ring paints just outside the box, so the surface behind the element is the
  // adjacent colour that matters for WCAG 1.4.11 / 2.4.13
  const behind = bgOf(el.parentElement || document.body);
  const own = parse(cs.backgroundColor);
  const ring = oc && oc.a > 0 ? oc : null;
  const vsBehind = ring ? ratio(ring, behind) : 0;
  const vsOwn = ring && own && own.a > 0 ? ratio(ring, own) : null;
  const offset = parseFloat(cs.outlineOffset) || 0;
  let clipped = false, node = el.parentElement;
  while (node && node !== document.body) {
    const st = getComputedStyle(node);
    if (["hidden", "clip"].includes(st.overflow) || st.overflowX === "hidden") {
      const er = el.getBoundingClientRect(), pr = node.getBoundingClientRect();
      if (er.left - 3 < pr.left || er.right + 3 > pr.right ||
          er.top - 3 < pr.top || er.bottom + 3 > pr.bottom) { clipped = true; break; }
    }
    node = node.parentElement;
  }
  return {
    sel: el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") +
         (typeof el.className === "string" && el.className ? "." + el.className.split(/\s+/)[0] : ""),
    label: (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 30),
    width, style, offset,
    ring: cs.outlineColor,
    vsBehind: Math.round(vsBehind * 100) / 100,
    vsOwn: vsOwn === null ? null : Math.round(vsOwn * 100) / 100,
    clipped,
    // With an offset the ring is separated from the element, so the adjacent colour is
    // the surface behind it. Without one, the ring touches the fill and must contrast
    // with that too.
    pass: width >= 2 && style !== "none" && vsBehind >= 3.0 && !clipped &&
          (offset >= 1 || vsOwn === null || vsOwn >= 3.0),
  };
}
"""

JS_FOCUS_RESET = r"""
() => { document.querySelectorAll(':focus').forEach((e) => e.blur());
        document.body.setAttribute('tabindex', '-1'); document.body.focus(); }
"""


def audit_focus(page, limit=45):
    """Walk the real Tab order and measure :focus-visible on whatever receives it."""
    page.evaluate(JS_FOCUS_RESET)
    rows, seen = [], set()
    for _ in range(limit):
        page.keyboard.press("Tab")
        m = page.evaluate(JS_FOCUS_CURRENT)
        if not m:
            continue
        key = (m["sel"], m["label"])
        if key in seen:
            continue
        seen.add(key)
        rows.append(m)
    return rows


JS_OVERLAP = r"""
([v]) => {
  const bad = [];
  const sticky = (e) => {
    for (let n = e; n && n !== document.body; n = n.parentElement) {
      const p = getComputedStyle(n).position;
      if (p === 'sticky' || p === 'fixed') return true;
    }
    return false;
  };
  // a rect clipped by every scrolling ancestor, so a child scrolled out of view is not
  // compared as if it were still painted where its layout box says it is
  const clipped = (e) => {
    const b0 = e.getBoundingClientRect();
    let top = b0.top, left = b0.left, bottom = b0.bottom, right = b0.right;
    for (let n = e.parentElement; n; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.overflowY !== 'visible' || cs.overflowX !== 'visible') {
        const nb = n.getBoundingClientRect();
        top = Math.max(top, nb.top); left = Math.max(left, nb.left);
        bottom = Math.min(bottom, nb.bottom); right = Math.min(right, nb.right);
      }
      if (cs.position === 'sticky' || cs.position === 'fixed') break;
    }
    return {top, left, bottom, right, width: Math.max(0, right - left), height: Math.max(0, bottom - top)};
  };

  const vis = (e) => {
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return false;
    if (e.closest('[hidden]') || e.closest('.sr-only')) return false;
    const r = e.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const view = document.querySelector('#view-' + v) || document.body;
  const nodes = [...view.querySelectorAll('*')].filter(e => vis(e) && !sticky(e) && e.textContent.trim().length);
  const rects = nodes.map(e => [e, clipped(e)]).filter(([, r]) => r.width > 1 && r.height > 1);
  for (let i = 0; i < rects.length; i++) {
    for (let j = i + 1; j < rects.length; j++) {
      const [a, ra] = rects[i], [b, rb] = rects[j];
      if (a.contains(b) || b.contains(a)) continue;
      // scrollers legitimately clip their own children
      if (a.closest('.rail-list,.insp-body,.cmp-body,.gal-grid,.drawer-body') &&
          b.closest('.rail-list,.insp-body,.cmp-body,.gal-grid,.drawer-body')) continue;
      const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ox > 3 && oy > 3) {
        const ta = a.textContent.trim().slice(0, 24), tb = b.textContent.trim().slice(0, 24);
        if (!ta || !tb) continue;
        bad.push(`${a.tagName.toLowerCase()}.${(a.className||'').toString().split(' ')[0]} "${ta}" ∩ ${b.tagName.toLowerCase()}.${(b.className||'').toString().split(' ')[0]} "${tb}" (${Math.round(ox)}x${Math.round(oy)})`);
      }
    }
  }
  return bad.slice(0, 10);
}
"""

JS_METRICS = r"""
() => {
  const small = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    if (!n.textContent.trim()) continue;
    const el = n.parentElement;
    if (!el || el.closest("[hidden]")) continue;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden") continue;
    const px = parseFloat(cs.fontSize);
    if (px < 11) {
      small.push({ sel: el.tagName.toLowerCase() + (el.id ? "#" + el.id : ""),
                   px, text: n.textContent.trim().slice(0, 40) });
    }
  }
  return {
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
    innerHeight: window.innerHeight,
    scrollHeight: document.documentElement.scrollHeight,
    small: small.slice(0, 12),
    smallCount: small.length,
  };
}
"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def spawn_server():
    port = free_port()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "backend"))
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "agentshield.api.app:app",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    import urllib.request
    deadline = time.time() + 40
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1):
                return proc, f"http://127.0.0.1:{port}"
        except Exception:
            time.sleep(0.3)
    proc.kill()
    raise SystemExit("server did not start")


def enter_demo(page) -> None:
    """Walk through the gate the way a judge does: a display name, then in."""
    page.wait_for_selector("#acc-name", state="visible", timeout=15000)
    page.fill("#acc-name", "UI audit")
    page.click("#acc-submit")
    page.wait_for_function("document.body.dataset.auth === 'in'", timeout=15000)
    page.wait_for_timeout(400)


def leave_demo(page) -> None:
    """Sign out, so the gate can be measured again."""
    page.click("#btn-signout")
    page.wait_for_timeout(250)
    page.click("#confirm-out-ok")
    page.wait_for_function("document.body.dataset.auth === 'out'", timeout=15000)
    page.wait_for_timeout(400)


def measure(page, report, theme, view, wait=700):
    """Contrast + focus for whatever is on screen right now."""
    page.wait_for_timeout(wait)
    texts = page.evaluate(JS_TEXT)
    bad = [t for t in texts if t["ratio"] < t["min"]]
    report["text"].append({
        "theme": theme, "view": view, "nodes": len(texts),
        "min_ratio": min((t["ratio"] for t in texts), default=None),
        "failures": bad,
    })
    for t in bad:
        report["failures"].append(
            f"text {theme}/{view} {t['sel']} {t['ratio']}:1 < {t['min']} ({t['text']!r})")
    focus = audit_focus(page)
    badf = [f for f in focus if not f["pass"]]
    report["focus"].append({
        "theme": theme, "view": view, "controls": len(focus),
        "min_ring_ratio": min((f["vsBehind"] for f in focus), default=None),
        "failures": badf,
    })
    for f in badf:
        report["failures"].append(
            f"focus {theme}/{view} {f['sel']} width={f['width']} "
            f"ratio={f['vsBehind']} clipped={f['clipped']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--spawn", action="store_true")
    ap.add_argument("--json", default="")
    ap.add_argument("--widths", default="")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    proc = None
    url = args.url
    if args.spawn:
        proc, url = spawn_server()

    widths = [int(w) for w in args.widths.split(",")] if args.widths else WIDTHS
    report = {"url": url, "text": [], "focus": [], "layout": [], "scroll": [],
              "overlap": [], "failures": []}

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 950},
                                    reduced_motion="reduce")
            page.goto(url, wait_until="networkidle")
            page.wait_for_timeout(1200)
            # Resting-state measurement: a colour caught mid-transition is not what a
            # reader sees, and it made earlier runs flaky.
            page.add_style_tag(content="*,*::before,*::after{transition:none !important;"
                                       "animation:none !important;}")
            page.add_script_tag(content=JS_CONTRAST)

            for theme in THEMES:
                page.evaluate(f"document.body.dataset.theme = '{theme}'")
                page.wait_for_timeout(200)
                measure(page, report, theme, GATE, wait=800)
                enter_demo(page)
                for view in VIEWS:
                    page.click(f'.view-btn[data-view="{view}"]')
                    measure(page, report, theme, view,
                            wait=1600 if view in ("gallery", "compare") else 800)
                leave_demo(page)

            # layout: every width, both themes, the primary screen of each view
            page.evaluate("document.body.dataset.theme = 'ledger'")
            for w in widths:
                page.set_viewport_size({"width": w, "height": 900})
                page.wait_for_timeout(150)
                gate_m = page.evaluate(JS_METRICS)
                if gate_m["scrollWidth"] > gate_m["innerWidth"] + 1:
                    report["failures"].append(
                        f"layout {w}px {GATE}: scrollWidth {gate_m['scrollWidth']} > "
                        f"{gate_m['innerWidth']}")
                gate_ov = page.evaluate(JS_OVERLAP, [GATE])
                report["overlap"].append({"width": w, "view": GATE, "hits": gate_ov})
                for hit in gate_ov:
                    report["failures"].append(f"overlap {w}px {GATE}: {hit}")
                enter_demo(page)
                for view in VIEWS:
                    page.click(f'.view-btn[data-view="{view}"]')
                    page.wait_for_timeout(600)
                    m = page.evaluate(JS_METRICS)
                    overflow = m["scrollWidth"] > m["innerWidth"] + 1
                    report["layout"].append({
                        "width": w, "view": view, "scrollWidth": m["scrollWidth"],
                        "innerWidth": m["innerWidth"], "overflow": overflow,
                        "small_count": m["smallCount"], "small": m["small"],
                    })
                    if overflow:
                        report["failures"].append(
                            f"layout {w}px {view}: scrollWidth {m['scrollWidth']} > {m['innerWidth']}")
                    ov = page.evaluate(JS_OVERLAP, [view])
                    report["overlap"].append({"width": w, "view": view, "hits": ov})
                    for hit in ov:
                        report["failures"].append(f"overlap {w}px {view}: {hit}")

                    if m["smallCount"]:
                        report["failures"].append(
                            f"font {w}px {view}: {m['smallCount']} text node(s) under 11px")

                    # The page must actually scroll when there is more page than viewport.
                    # This is the check that was missing when a `overflow` trap made every
                    # view silently unscrollable while every other gate passed.
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(120)
                    page.mouse.move(m["innerWidth"] // 2, max(240, m["innerHeight"] // 2))
                    page.mouse.wheel(0, 600)
                    page.wait_for_timeout(450)
                    scrolled = page.evaluate(
                        "() => window.scrollY || document.documentElement.scrollTop")
                    page.evaluate("window.scrollTo(0, 0)")
                    needs_scroll = m["scrollHeight"] > m["innerHeight"] + 2
                    report["scroll"].append({
                        "width": w, "view": view, "docH": m["scrollHeight"],
                        "winH": m["innerHeight"], "moved": scrolled,
                    })
                    # Console only: the columns are the scrollers at desktop widths. If a
                    # column has more rows than its box, the wheel over it must move it.
                    if w >= 1101 and view == "console":
                        box = page.evaluate("""() => {
                          const r = document.querySelector('.rail-list');
                          if (!r) return null;
                          const b = r.getBoundingClientRect();
                          return {x: b.x + b.width / 2, y: b.y + Math.min(b.height / 2, 120),
                                  can: r.scrollHeight > r.clientHeight + 2, top: r.scrollTop};
                        }""")
                        if box and box["can"]:
                            page.mouse.move(box["x"], box["y"])
                            page.mouse.wheel(0, 300)
                            page.wait_for_timeout(350)
                            moved = page.evaluate(
                                "() => document.querySelector('.rail-list').scrollTop")
                            report["scroll"].append({
                                "width": w, "view": "console/rail",
                                "docH": 0, "winH": 0, "moved": int(moved),
                            })
                            if moved <= 0:
                                report["failures"].append(
                                    f"scroll {w}px console: the scenario list has more rows "
                                    f"than its box but the wheel moved it 0")
                            page.evaluate("() => { document.querySelector('.rail-list').scrollTop = 0; }")

                    if needs_scroll and scrolled <= 0:
                        report["failures"].append(
                            f"scroll {w}px {view}: page needs {m['scrollHeight'] - m['innerHeight']}px "
                            f"but the wheel moved it 0")
                leave_demo(page)
            browser.close()
    finally:
        if proc:
            proc.terminate()

    # ── print ────────────────────────────────────────────────────────────────
    print("\nTEXT CONTRAST (rendered, per screen per palette)")
    for row in report["text"]:
        bad = len(row["failures"])
        flag = "ok  " if bad == 0 else f"FAIL({bad})"
        print(f"  {flag:8s} {row['theme']:9s} {row['view']:9s} "
              f"nodes={row['nodes']:3d} min={row['min_ratio']}")

    print("\nFOCUS INDICATORS")
    for row in report["focus"]:
        bad = len(row["failures"])
        flag = "ok  " if bad == 0 else f"FAIL({bad})"
        print(f"  {flag:8s} {row['theme']:9s} {row['view']:9s} "
              f"controls={row['controls']:3d} min_ring={row['min_ring_ratio']}")

    print("\nOVERLAP (text boxes that sit on top of each other)")
    for row in report["overlap"]:
        print(f"  {'ok  ' if not row['hits'] else 'FAIL':8s} {row['width']:5d}px {row['view']:9s} "
              f"hits={len(row['hits'])}")

    print("\nSCROLL (the wheel must move the page when it has more than a screen to show)")
    for row in report["scroll"]:
        need = row["docH"] > row["winH"] + 2
        ok = (row["moved"] > 0) or not need
        print(f"  {'ok  ' if ok else 'FAIL':8s} {row['width']:5d}px {row['view']:9s} "
              f"doc={row['docH']:5d} win={row['winH']:4d} moved={row['moved']:5d}")

    print("\nLAYOUT / LEGIBILITY")
    for row in report["layout"]:
        state = "overflow" if row["overflow"] else "ok"
        print(f"  {row['width']:5d}px {row['view']:9s} {state:9s} "
              f"small_text={row['small_count']}")

    if report["failures"]:
        print("\nFAILURES")
        for f in report["failures"]:
            print("  ·", f)
    else:
        print("\nall checks passed")

    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwritten to {args.json}")

    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
