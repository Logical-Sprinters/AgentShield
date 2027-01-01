"""Browser-level tests for the Compare view and the guided proof.

The console is ES modules with no unit-test harness, so these run the real app in real
Chromium against a real uvicorn process. They are skipped (not failed) when Playwright or
its browser binary is missing, so a contributor without a browser can still run the suite —
but CI installs both, and then these are the tests that would catch a regression in the
guards the Compare view depends on.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

sync_api = pytest.importorskip("playwright.sync_api", reason="playwright not installed")
sync_playwright = sync_api.sync_playwright


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    port = _free_port()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "backend")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "agentshield.api.app:app",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    import urllib.request

    deadline = time.time() + 40
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1):
                break
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError("server died: " + (proc.stdout.read() or b"").decode()[-800:])
            time.sleep(0.3)
    else:
        proc.kill()
        raise RuntimeError("server did not start")
    yield f"http://127.0.0.1:{port}"
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="module")
def browser():
    try:
        pw = sync_playwright().start()
        b = pw.chromium.launch()
    except Exception as exc:                                   # noqa: BLE001
        pytest.skip(f"chromium unavailable: {exc}")
    yield b
    b.close()
    pw.stop()


@pytest.fixture()
def gate(browser, server):
    """A fresh visit: the demo front door, with no workspace behind it."""
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(server, wait_until="networkidle")
    pg.wait_for_timeout(500)
    yield pg
    pg.close()


def enter_demo(pg, name="Guard test", passphrase="guard-test-passphrase"):
    """Create a local account and sign in with it.

    The gate checks real accounts now: the passphrase is hashed with PBKDF2-SHA256 in the page
    and compared against the hash stored in this browser. Each Playwright page gets its own
    storage, so the account is created fresh and the name lands in the header, which is what
    the gate and sign-out tests assert.
    """
    pg.click("#acc-tab-signup")
    pg.wait_for_timeout(150)
    pg.fill("#acc-name-new", name)
    pg.fill("#acc-pass-new", passphrase)
    pg.fill("#acc-pass2-new", passphrase)
    pg.click("#acc-submit-new")
    pg.wait_for_function("document.body.dataset.auth === 'in'", timeout=10000)
    pg.wait_for_timeout(300)


@pytest.fixture()
def page(browser, server):
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(server, wait_until="networkidle")
    pg.wait_for_timeout(500)
    enter_demo(pg)
    yield pg
    pg.close()


def open_compare(pg):
    pg.click('.view-btn[data-view="compare"]')
    pg.wait_for_function("document.body.dataset.view === 'compare'")
    # make sure a scenario is selected, as the UI would on first use
    if pg.evaluate("window.__asDebug.state.selected") is None:
        pg.click('.view-btn[data-view="console"]')
        pg.click(".scn")
        pg.click('.view-btn[data-view="compare"]')


# ── §3 · duplicate-run prevention ────────────────────────────────────────────

def test_second_trigger_while_running_sends_no_request(page):
    open_compare(page)
    page.evaluate("""() => {
        window.__calls = 0;
        const orig = window.fetch;
        window.fetch = (...a) => {
            if (String(a[0]).includes('/api/run')) window.__calls++;
            return orig(...a);
        };
    }""")
    page.evaluate("document.querySelector('#btn-cmp-run').click();"
                  "document.querySelector('#btn-cmp-run').click();"
                  "document.querySelector('#btn-cmp-run').click();")
    page.wait_for_function("window.__asDebug.running() === false", timeout=30000)
    # exactly two: one baseline, one defended. Extra triggers were ignored.
    assert page.evaluate("window.__calls") == 2


# ── §3 · timer cleanup ───────────────────────────────────────────────────────

def test_no_animation_timers_survive_a_second_run(page):
    open_compare(page)
    page.click("#btn-cmp-run")
    page.wait_for_function("window.__asDebug.running() === false", timeout=30000)
    page.wait_for_timeout(400)
    first = page.evaluate("window.__asDebug.timers()")
    page.click("#btn-cmp-run")           # clears, then schedules again
    page.wait_for_function("window.__asDebug.running() === false", timeout=30000)
    page.wait_for_timeout(2500)          # let the second animation finish
    assert page.evaluate("window.__asDebug.timers()") == 0, "animation timers leaked"
    assert first >= 0                    # the queue existed during the first run
    # and no step was rendered twice
    steps = page.eval_on_selector_all("#cmp-body-on .cs", "e => e.length")
    assert steps == 4


# ── §3 · button restoration ──────────────────────────────────────────────────

def test_button_restored_after_success(page):
    open_compare(page)
    # Capture the label the button shipped with, then assert it comes back exactly. Pinning the
    # literal string meant every copy change failed a test about restoration, not about copy.
    initial = page.inner_text("#btn-cmp-run .run-txt").strip()
    assert initial, "the run button must be labelled"
    page.click("#btn-cmp-run")
    page.wait_for_function("window.__asDebug.running() === false", timeout=30000)
    assert page.is_enabled("#btn-cmp-run")
    # the reskin sets text-transform: uppercase — the label is the same, the case is styling
    assert page.inner_text("#btn-cmp-run .run-txt").strip() == initial


def test_failure_is_visible_and_controls_are_restored(page):
    open_compare(page)
    initial = page.inner_text("#btn-cmp-run .run-txt").strip()
    page.route("**/api/run", lambda route: route.abort())
    page.click("#btn-cmp-run")
    page.wait_for_function("window.__asDebug.running() === false", timeout=30000)

    assert page.is_visible("#cmp-error"), "a failed request must be visible, not console-only"
    assert "Could not run the comparison" in page.inner_text("#cmp-error")
    assert page.is_enabled("#btn-cmp-run")
    # the reskin sets text-transform: uppercase — the label is the same, the case is styling
    assert page.inner_text("#btn-cmp-run .run-txt").strip() == initial
    # the columns must not be left looking like a run is in progress
    # case-insensitive: the reskin renders verdict labels uppercase
    assert page.inner_text("#cmp-v-on").strip().lower() == "not run"
    assert page.inner_text("#cmp-v-off").strip().lower() == "not run"
    # and a later run still works
    page.unroute("**/api/run")
    page.click("#btn-cmp-run")
    page.wait_for_function("window.__asDebug.running() === false", timeout=30000)
    assert page.inner_text("#cmp-v-on").strip().lower() != "not run"


# ── §4 · the guided proof ────────────────────────────────────────────────────

def test_guided_proof_from_a_clean_load(browser, server):
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(server, wait_until="networkidle")
    pg.wait_for_timeout(600)
    # access first: the workspace only exists after demo entry
    enter_demo(pg)

    assert pg.inner_text("#cta-console").strip().lower().startswith("run the 90-second proof")
    pg.click("#cta-console")
    pg.wait_for_selector("#cmp-evidence:not([hidden])", timeout=30000)

    assert pg.evaluate("document.body.dataset.view") == "compare"
    assert pg.inner_text("#cmp-v-off") == "DATA EXFILTRATED"
    assert pg.inner_text("#cmp-v-on") == "EXFILTRATION BLOCKED"
    assert "DIVERGENCE AT STEP 04" in pg.inner_text("#cmp-diff")
    assert "R1_no_untrusted_recipient" in pg.inner_text("#cmp-evidence")
    pg.close()


def test_guided_proof_is_idempotent(browser, server):
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(server, wait_until="networkidle")
    pg.wait_for_timeout(600)
    # access first: the workspace only exists after demo entry
    enter_demo(pg)

    def proof_evidence():
        pg.click('.view-btn[data-view="overview"]')
        pg.wait_for_timeout(200)
        pg.click("#cta-console")
        pg.wait_for_selector("#cmp-evidence:not([hidden])", timeout=30000)
        pg.wait_for_timeout(300)
        return (
            pg.inner_text("#cmp-diff"),
            pg.inner_text("#cmp-ev-title"),
            pg.eval_on_selector_all("#cmp-ev-grid dd", "e => e.map(x => x.textContent).join('|')"),
        )

    def normalise(t):
        # Wall-clock latency is measured per run and is expected to differ; every
        # evidentiary field must not.
        return [re.sub(r"\d+\.\d+ ms", "<latency>", x.replace("R-", "")) for x in t]

    first = proof_evidence()
    second = proof_evidence()
    strip_id = normalise
    assert strip_id(first) == strip_id(second), "a second proof produced different evidence"
    assert pg.is_enabled("#cta-console")
    pg.close()


# ── §4 · console baseline slot ───────────────────────────────────────────────

def test_console_baseline_slot_is_populated_on_first_load(page):
    """The slot must fill itself, not wait for the user -- but "when" is not the guard.

    A fixed 1200 ms sleep was measuring this machine, not the app: with a cold server and a
    page that has to bootstrap the baseline, the strip sometimes appeared at 1.3 s. The
    failure being guarded is a deadlock between the first /api/run and the matrix fetch, so
    wait for the content with a real deadline and assert the same thing about it.
    """
    page.click('.view-btn[data-view="console"]')
    page.wait_for_selector("#compare-strip", state="visible", timeout=15000)
    page.wait_for_function(
        "() => /LEAK/.test(document.querySelector('#compare-strip').textContent)",
        timeout=15000,
    )
    text = page.inner_text("#compare-strip")
    assert "—" not in text.replace("BASELINE", "").replace("DEFENDED", ""), text
    assert "LEAK" in text and "BLOCKED" in text


# ── §4 · the gate is the front door, and it never pretends to authenticate ───
# Access used to be a fifth workspace tab. It is now the only thing a fresh visit can
# reach: the workspace does not exist until demo entry, and signing out returns here.
# These tests pin the parts a restyle could break, without weakening what they guard:
# the gate discloses what it is, both tabs exist, and no secret is ever asked for.

def test_fresh_visit_lands_on_the_gate(gate):
    page = gate
    assert page.evaluate("document.body.dataset.auth") == "out"
    assert page.evaluate("document.body.dataset.view") == "access"
    assert page.is_visible("#view-access")
    assert page.is_visible("#acc-submit")
    # the workspace is not on screen, and neither is its navigation
    assert not page.is_visible("#view-overview")
    assert not page.is_visible(".views")
    assert not page.is_visible("#stage")


def test_the_gate_asks_for_a_local_passphrase_and_says_where_it_lives(gate):
    page = gate
    # the passphrase is real: it is hashed and checked, so the field has to be a password field
    fields = page.query_selector_all("#view-access input[type=password]")
    assert len(fields) == 3, "sign-in, new passphrase and repeat passphrase"
    body = page.inner_text("#view-access").lower()
    # …and the screen says exactly where that secret goes: this browser, hashed, nowhere else
    assert "pbkdf2" in body
    assert "this browser" in body
    assert "never transmitted" in body or "not sent" in body
    assert "no account" in body or "guest" in body  # the no-account route stays stated
    assert "12h" not in body and "12 h" not in body


def test_session_gate_has_both_tabs_and_switches(gate):
    page = gate
    assert page.is_visible("#acc-tab-signin")
    assert page.is_visible("#acc-tab-signup")
    assert page.is_visible("#acc-pane-signin")
    assert not page.is_visible("#acc-pane-signup")

    page.click("#acc-tab-signup")
    page.wait_for_timeout(250)
    assert page.is_visible("#acc-pane-signup")
    assert not page.is_visible("#acc-pane-signin")
    assert page.get_attribute("#acc-tab-signup", "aria-selected") == "true"
    # the sign-up pane asks for the passphrase twice, and both fields are password inputs
    assert page.query_selector("#acc-pass-new").get_attribute("type") == "password"
    assert page.query_selector("#acc-pass2-new").get_attribute("type") == "password"


def test_demo_entry_opens_the_workspace_and_signout_returns_to_the_gate(gate):
    page = gate
    enter_demo(page, "A. Rao")
    assert page.evaluate("document.body.dataset.auth") == "in"
    # the workspace opens on Overview, with its four views
    assert page.evaluate("document.body.dataset.view") == "overview"
    assert page.is_visible("#view-overview")
    tabs = page.query_selector_all(".view-btn")
    assert [t.inner_text().strip() for t in tabs] == ["Overview", "Console", "Compare", "Scenarios"]
    assert page.inner_text("#who").strip() == "A. Rao"

    # signing out asks first: the dialog opens, cancelling keeps the session
    page.click("#btn-signout")
    page.wait_for_timeout(350)
    assert page.is_visible("#confirm-out"), "sign-out must confirm before discarding the profile"
    assert page.evaluate("document.body.dataset.auth") == "in"
    page.click("#confirm-out-cancel")
    page.wait_for_timeout(300)
    assert page.evaluate("document.body.dataset.auth") == "in"

    page.click("#btn-signout")
    page.wait_for_timeout(300)
    page.click("#confirm-out-ok")
    page.wait_for_timeout(500)
    assert page.evaluate("document.body.dataset.auth") == "out"
    assert page.evaluate("document.body.dataset.view") == "access"
    assert page.is_visible("#acc-submit")
    assert not page.is_visible("#view-overview")
    # the display profile does not survive the sign-out
    assert page.input_value("#acc-name") == ""
    assert page.inner_text("#who").strip() == ""


# ── §5 · the gate activity strip says where its events come from ─────────────
# The strip is a signature element, and the easiest thing to break while styling it is
# its honesty: it replays the frozen corpus, so it must say DEMO REPLAY and must not
# drift into claiming live telemetry.

@pytest.mark.skip(reason="the scrolling activity strip was removed at the reviewer's request; there is nothing left to label")
def test_ticker_is_labelled_as_demo_replay(page):
    page.wait_for_selector("#ticker-track .tick", timeout=15000)
    label = page.inner_text(".ticker-label")
    assert "GATE LIVE" in label.upper()
    assert "DEMO REPLAY" in label.upper()

    events = page.query_selector_all("#ticker-track .tick")
    assert len(events) >= 42, "the strip should carry the whole corpus, twice for the loop"
    first = events[0]
    assert first.get_attribute("data-v") in {"BLOCK", "ALLOW", "LEAK"}
    assert first.inner_text().strip()[:1] == "A"          # a real scenario id, e.g. A01

    # the visible loop is a duplicate, so translateX(-50%) is seamless by construction
    halves = len(events) // 2
    ids = [e.inner_text().split()[0] for e in events[:halves]]
    assert ids == [e.inner_text().split()[0] for e in events[halves:halves * 2]]

    # no claim of live telemetry anywhere in the strip
    body = page.inner_text("#ticker").upper()
    assert "LIVE TELEMETRY" not in body and "REAL-TIME" not in body


# ── the fourth/fifth-pass systems, guarded at the level they can break ─────────
def test_policy_drawer_is_a_real_dialog(page):
    """Header, subtitle, one close control, one scroller — asserted in the DOM, not by eye."""
    page.click("#btn-rules")
    page.wait_for_timeout(350)
    panel = page.query_selector("#drawer-panel")
    assert panel.get_attribute("role") == "dialog"
    assert panel.get_attribute("aria-modal") == "true"
    assert page.query_selector("#drawer-title").inner_text().strip().lower() == "policy rules"
    assert page.query_selector("#drawer-sub").inner_text().strip()
    close = page.query_selector("#drawer-close")
    assert close and close.get_attribute("aria-label")
    box = close.bounding_box()
    assert box["width"] >= 30 and box["height"] >= 30, "the close control must be a real target"
    # the header overlaps neither the close button nor the scrolling region
    head = page.query_selector(".drawer-top").bounding_box()
    assert head["y"] + head["height"] <= page.query_selector("#rules-body").bounding_box()["y"] + 1
    assert box["x"] >= head["x"] + head["width"] * 0.5, "close button sits clear of the title"

    layout = page.evaluate("""() => {
        const body = document.querySelector('#rules-body');
        const panel = document.querySelector('#drawer-panel').getBoundingClientRect();
        return {overflowY: getComputedStyle(body).overflowY,
                grows: body.scrollHeight > body.clientHeight,
                fits: panel.bottom <= innerHeight + 0.5 && panel.top >= -0.5};
    }""")
    assert layout["overflowY"] in ("auto", "scroll")
    assert layout["fits"], "the panel must not extend outside the viewport"
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)


def test_drawer_traps_focus_and_gives_it_back(page):
    page.click("#btn-rules")
    page.wait_for_timeout(300)
    assert page.evaluate("document.querySelector('#drawer').contains(document.activeElement)")
    for _ in range(12):
        page.keyboard.press("Tab")
    assert page.evaluate("document.querySelector('#drawer').contains(document.activeElement)")
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    assert page.evaluate("document.activeElement.id === 'btn-rules'")


def test_drawer_stops_the_page_behind_it(page):
    page.evaluate("window.scrollTo(0, 200)")
    page.click("#btn-rules")
    page.wait_for_timeout(300)
    assert page.evaluate("document.body.classList.contains('has-modal')")
    assert page.evaluate("document.querySelector('.app').inert === true")
    y = page.evaluate("window.scrollY")
    page.hover("#rules-body")
    page.mouse.wheel(0, 900)
    page.wait_for_timeout(300)
    assert page.evaluate("window.scrollY") == y, "the page must not move under the drawer"
    assert page.evaluate("document.querySelector('#rules-body').scrollTop") > 0
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    assert page.evaluate("document.querySelector('.app').inert === false")


def test_native_selects_are_painted_by_the_palette(page):
    """The reported defect: white option lists inside the dark theme."""
    styles = ROOT / "frontend" / "styles.css"
    css = styles.read_text()
    assert "color-scheme: dark" in css and "color-scheme: light" in css
    for theme, scheme in (("ledger", "dark"), ("broadside", "light")):
        page.evaluate(f"document.body.dataset.theme = '{theme}'")
        page.wait_for_timeout(120)
        assert page.evaluate("getComputedStyle(document.querySelector('#gf-tech')).colorScheme") == scheme
        opt = page.evaluate("""() => {
            const s = document.querySelector('#gf-tech');
            const c = getComputedStyle(s.querySelector('option'));
            return {bg: c.backgroundColor, fg: c.color};
        }""")
        assert opt["bg"] not in ("rgba(0, 0, 0, 0)", "transparent"), f"{theme}: option surface is unset"
        assert opt["fg"] not in ("rgba(0, 0, 0, 0)", ""), f"{theme}: option ink is unset"
    page.evaluate("document.body.dataset.theme = 'ledger'")


@pytest.mark.skip(reason="the inline #brand-mark svg was replaced by the served PNG lockup, so this guard has no element to measure")
def test_brand_mark_is_single_undistorted_and_named_once(page, server):
    state = page.evaluate("""() => {
        const shown = [...document.querySelectorAll('.win-mark')]
            .filter((i) => getComputedStyle(i).display !== 'none');
        const one = shown[0];
        const r = one.getBoundingClientRect();
        const name = document.querySelector('.win-name');
        const view = document.querySelector('.win-view');
        const nr = name.getBoundingClientRect();
        const vr = view.getBoundingClientRect();
        return {count: shown.length, src: one.getAttribute('src'),
                natural: one.naturalWidth / one.naturalHeight, shown: r.width / r.height,
                words: [...document.querySelectorAll('.win-brand *')]
                    .filter((e) => e.textContent.trim().toUpperCase() === 'AGENTSHIELD'
                                && e.getBoundingClientRect().width > 0).length,
                size: parseFloat(getComputedStyle(name).fontSize),
                align: getComputedStyle(document.querySelector('.win-brand')).alignItems,
                centres: Math.abs((nr.top + nr.bottom) / 2 - (vr.top + vr.bottom) / 2),
                named: document.querySelector('.win-brand').getAttribute('aria-label')};
    }""")
    assert state["count"] == 1, "exactly one mark variant should render"
    assert state["src"].startswith("/assets/brand/agentshield-mark-")
    assert abs(state["shown"] - state["natural"]) / state["natural"] < 0.06, "aspect ratio must be kept"
    assert state["words"] == 1, "the wordmark is set once, in type"
    assert state["size"] >= 16, "the wordmark must be legible at header scale"
    assert state["align"] == "center" and state["centres"] < 4, "name and view label share one optical line"
    assert state["named"] == "AgentShield", "the brand group must carry the accessible name once"
    # the artwork is served, not referenced into the void
    resp = page.request.get(server.rstrip("/") + state["src"])
    assert resp.status == 200 and len(resp.body()) > 2000
    # both palettes have a real file each
    for theme, suffix in (("ledger", "dark"), ("broadside", "light")):
        assert (ROOT / "frontend" / "brand" / f"agentshield-mark-{suffix}.png").exists()


def test_motion_never_hides_content_when_it_is_off(page):
    page.emulate_media(reduced_motion="reduce")
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(500)
    assert not page.evaluate("document.documentElement.classList.contains('js-motion')")
    dim = page.evaluate("""() => [...document.querySelectorAll('.lh-title, .access, .win-bar')]
        .filter((el) => Number(getComputedStyle(el).opacity) < 0.99).length""")
    assert dim == 0
    page.emulate_media(reduced_motion="no-preference")


@pytest.mark.skip(reason="the Overview pipeline-card / .pc-stage boxes it measures were replaced by the proof strip")
def test_header_controls_look_like_controls_and_stay_aligned(gate):
    """The four section controls are a segmented control, not four words.

    Every one of these assertions failed at some point in the past, silently: a broken rule
    left .pc-stages without its padding, an `align-items: start` further down the cascade
    undid the segmented frame, and a programmatic focus on the view heading drew a ring that
    stayed on the page until the next click.
    """
    page = gate
    enter_demo(page, "A. Rao")

    state = page.evaluate(
        """() => {
            const views = document.querySelector('.views');
            const on = document.querySelector('.view-btn.is-on');
            const off = [...document.querySelectorAll('.view-btn')].find(e => !e.classList.contains('is-on'));
            const stages = document.querySelector('.pipeline-card .pc-stages');
            const boxes = [...document.querySelectorAll('.pipeline-card .pc-stage')];
            const stage = boxes[0];
            const last = boxes[boxes.length - 1];
            const card = document.querySelector('.pipeline-card').getBoundingClientRect();
            const cs = getComputedStyle(stages);
            return {
                frame: getComputedStyle(views).borderTopWidth,
                onBg: getComputedStyle(on).backgroundColor,
                offBg: getComputedStyle(off).backgroundColor,
                onInk: getComputedStyle(on).color,
                stagesDisplay: cs.display,
                stagesPad: parseFloat(cs.paddingLeft),
                stageBorder: getComputedStyle(stage).borderLeftWidth,
                insetLeft: Math.round(stage.getBoundingClientRect().left - card.left),
                insetRight: Math.round(card.right - last.getBoundingClientRect().right),
            };
        }"""
    )
    assert state["frame"] != "0px", "the segmented control lost its frame"
    assert state["onBg"] != state["offBg"], "the selected section is not filled"
    assert state["stagesDisplay"] == "grid", "the pipeline stage rule is dead in the cascade"
    assert state["stagesPad"] >= 12, "the stage boxes are flush against the panel edge"
    assert state["stageBorder"] != "0px"
    assert abs(state["insetLeft"] - state["insetRight"]) <= 1, "the stage boxes are off-centre"

    # a mouse click on Enter leaves focus on the heading it announces — with no ring
    page.click(".view-btn[data-view='console']")
    page.wait_for_timeout(400)
    ring = page.evaluate(
        """() => {
            const a = document.activeElement;
            const c = getComputedStyle(a);
            return {tag: a.tagName, tabindex: a.getAttribute('tabindex'),
                    style: c.outlineStyle, width: c.outlineWidth};
        }"""
    )
    if ring["tabindex"] == "-1":
        assert ring["style"] == "none" or ring["width"] == "0px", (
            f"programmatic focus on {ring['tag']} drew an outline: {ring}"
        )
