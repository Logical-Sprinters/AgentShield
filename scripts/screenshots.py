"""Capture the console's screens in both palettes.

Screenshots are not committed — they are 6 MB of JPEG that go stale on the next
CSS change. This script regenerates them on demand:

    python scripts/screenshots.py            # writes docs/screenshots/
    python scripts/screenshots.py --url ...  # against a server you already have

It expects a running server (``make run`` in another shell), or pass ``--spawn``
to start one on a free port for the duration of the capture.

42 files: 13 desktop views x 2 palettes, plus 8 mobile views x 2 palettes.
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
    print(f"wrote {len(list(out.glob('*.jpg')))} files to {out}")
    return 0


def shot(base: str, out: Path) -> None:
    from playwright.sync_api import sync_playwright

    def theme_switch(pg, theme: str) -> None:
        if pg.evaluate("document.body.dataset.theme") != theme:
            pg.click("#btn-theme")
            pg.wait_for_timeout(280)

    def enter(pg, name: str = "A. Rao") -> None:
        pg.fill("#acc-name", name)
        pg.click("#acc-submit")
        pg.wait_for_timeout(700)

    def grab(pg, name: str, suffix: str = "") -> None:
        pg.screenshot(path=str(out / f"{name}{suffix}.jpg"), quality=88, type="jpeg")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for theme in ("ledger", "broadside"):
            suf = "-dark" if theme == "ledger" else "-light"

            pg = browser.new_page(viewport={"width": 1560, "height": 980})
            pg.goto(base, wait_until="networkidle")
            pg.wait_for_timeout(500)
            theme_switch(pg, theme)
            grab(pg, "01-access", suf)

            enter(pg)
            grab(pg, "02-overview", suf)
            pg.set_viewport_size({"width": 1440, "height": 900})
            pg.wait_for_timeout(300)

            pg.click('.view-btn[data-view="console"]')
            pg.wait_for_timeout(600)
            grab(pg, "03-console", suf)

            pg.click("#btn-rules")
            pg.wait_for_timeout(600)
            grab(pg, "06-rules-open", suf)
            pg.evaluate("document.querySelector('#rules-body').scrollTop = 700")
            pg.wait_for_timeout(350)
            grab(pg, "06b-rules-scrolled", suf)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(450)
            grab(pg, "06c-rules-closed", suf)

            pg.click("#btn-run")
            pg.wait_for_timeout(2600)
            grab(pg, "09-console-internal-scroll", suf)
            pg.hover(".trace .step")
            pg.wait_for_timeout(300)
            grab(pg, "10-hover-row", suf)

            pg.click('.view-btn[data-view="compare"]')
            pg.wait_for_timeout(700)
            grab(pg, "04-compare", suf)
            pg.click('.view-btn[data-view="gallery"]')
            pg.wait_for_timeout(700)
            grab(pg, "05-gallery", suf)

            sel = pg.query_selector("#gf-tech")
            if sel:
                sel.focus()
                pg.wait_for_timeout(300)
                grab(pg, "08-select", suf)

            pg.click("#btn-signout")
            pg.wait_for_timeout(500)
            grab(pg, "11-confirm-signout", suf)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            pg.close()

            # first-run state, before anything has been dismissed
            pg = browser.new_page(viewport={"width": 1440, "height": 900})
            pg.goto(base, wait_until="networkidle")
            pg.wait_for_timeout(400)
            theme_switch(pg, theme)
            enter(pg)
            pg.click('.view-btn[data-view="console"]')
            pg.wait_for_timeout(800)
            grab(pg, "07-first-run-console", suf)
            pg.close()

            # 390 px
            def console(q):
                enter(q); q.click('.view-btn[data-view="console"]'); q.wait_for_timeout(700)

            def compare(q):
                enter(q); q.click('.view-btn[data-view="compare"]'); q.wait_for_timeout(700)

            def gallery(q):
                enter(q); q.click('.view-btn[data-view="gallery"]'); q.wait_for_timeout(700)

            def rules_open(q):
                enter(q); q.click("#btn-rules"); q.wait_for_timeout(600)

            def rules_closed(q):
                enter(q); q.click("#btn-rules"); q.wait_for_timeout(500)
                q.keyboard.press("Escape"); q.wait_for_timeout(400)

            def confirm(q):
                enter(q); q.click("#btn-signout"); q.wait_for_timeout(500)

            for name, setup in (
                ("01-access", lambda q: None),
                ("02-overview", enter),
                ("03-console", console),
                ("04-compare", compare),
                ("05-gallery", gallery),
                ("06-rules-open", rules_open),
                ("06c-rules-closed", rules_closed),
                ("11-confirm-signout", confirm),
            ):
                q = browser.new_page(viewport={"width": 390, "height": 844})
                q.goto(base, wait_until="networkidle")
                q.wait_for_timeout(400)
                theme_switch(q, theme)
                setup(q)
                q.wait_for_timeout(250)
                grab(q, name, f"{suf}-390")
                q.close()

        browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
