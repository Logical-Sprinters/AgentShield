"""Capture the 14 screenshots the README embeds, in both palettes.

The names this writes are exactly the names the repository commits, so
``git status`` is clean after a run and a stale frame is obvious:

    01-access        02-overview     03-console   04-compare   05-gallery
    06-rules         x {-dark,-light}                      (desktop, 1560x980)
    07-mobile        x {-dark,-light}                      (phone,   390x844)

    python scripts/screenshots.py            # writes docs/screenshots/
    python scripts/screenshots.py --url ...  # against a server you already have

It expects a running server (``make run`` in another shell), or pass ``--spawn``
to start one on a free port for the duration of the capture.
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(url: str, timeout: float = 30.0) -> None:
    import urllib.request
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"{url}/api/health", timeout=1).read()
            return
        except Exception:
            time.sleep(0.3)
    raise SystemExit(f"screenshots: nothing answered at {url}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--spawn", action="store_true", help="start a server on a free port")
    ap.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    proc = None
    base = args.url
    if args.spawn:
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "agentshield.api.app:app",
             "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
            cwd=ROOT, env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "backend")},
        )
    try:
        wait_for(base)
        shot(base, out)
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=10)
    written = sorted(p.name for p in out.glob("*.jpg"))
    print(f"wrote {len(written)} files to {out}")
    for name in written:
        print(f"  {name}")
    return 0


def shot(base: str, out: Path) -> None:
    """Write the fourteen committed frames — same names, same sizes, both palettes."""
    from playwright.sync_api import sync_playwright

    DESKTOP = {"width": 1560, "height": 980}
    PHONE = {"width": 390, "height": 844}

    def set_theme(pg, theme: str) -> None:
        pg.evaluate("(t) => { document.body.dataset.theme = t; }", theme)
        pg.wait_for_timeout(320)

    def enter(pg) -> None:
        pg.click("#acc-guest")
        pg.wait_for_timeout(800)

    def grab(pg, name: str, suf: str) -> None:
        pg.screenshot(path=str(out / f"{name}{suf}.jpg"), quality=88, type="jpeg")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for theme in ("ledger", "broadside"):
            suf = "-dark" if theme == "ledger" else "-light"

            pg = browser.new_page(viewport=DESKTOP)
            pg.goto(base, wait_until="networkidle")
            pg.wait_for_timeout(500)
            set_theme(pg, theme)

            grab(pg, "01-access", suf)                       # the gate, before the session

            enter(pg)
            pg.wait_for_timeout(600)
            grab(pg, "02-overview", suf)                     # the claim and the four numbers

            pg.click('.view-btn[data-view="console"]')
            pg.wait_for_timeout(700)
            pg.click("#btn-run")                             # a real run, so the trace has content
            pg.wait_for_timeout(6500)
            grab(pg, "03-console", suf)                      # the blocked call and its receipt

            pg.click('.view-btn[data-view="compare"]')
            pg.wait_for_timeout(800)
            grab(pg, "04-compare", suf)                      # both verdicts, before a run

            pg.click('.view-btn[data-view="gallery"]')
            pg.wait_for_timeout(900)
            grab(pg, "05-gallery", suf)                      # the 42-item corpus

            pg.click("#btn-rules")
            pg.wait_for_timeout(800)
            grab(pg, "06-rules", suf)                        # the policy drawer, open
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            pg.close()

            q = browser.new_page(viewport=PHONE, device_scale_factor=2)   # 780x1688 frames
            q.goto(base, wait_until="networkidle")
            q.wait_for_timeout(500)
            set_theme(q, theme)
            enter(q)
            q.wait_for_timeout(900)
            q.evaluate("window.scrollTo(0, 0)")              # the gate scrolls the page itself
            q.wait_for_timeout(600)
            grab(q, "07-mobile", suf)                        # one column, 390 px
            q.close()

        browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
