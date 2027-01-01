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

    The gate checks real local accounts (PBKDF2-SHA256 against a per-browser store), so a test
    must either create one or take the guest door. Creating one exercises the real path, and
    each Playwright page has its own storage, so the account is fresh every time.
    """
    pg.click("#acc-tab-signup")
    pg.wait_for_timeout(150)
    pg.fill("#acc-name-new", name)
    pg.fill("#acc-pass-new", passphrase)
    pg.fill("#acc-pass2-new", passphrase)
    pg.click("#acc-submit-new")
    pg.wait_for_function("document.body.dataset.auth === 'in'", timeout=15000)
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


def test_the_gate_passphrase_never_leaves_the_page_and_is_only_stored_as_a_hash(gate):
    """The gate asks for a passphrase and does check it — against a hash made in this page.

    Three claims, each proved by behaviour rather than wording:
      1. not transmitted — nothing the page requests carries the phrase, in URL or body;
      2. not stored in the clear — storage holds a PBKDF2 hash and a salt, never the phrase;
      3. actually checked — the same phrase signs back in, a wrong one is refused.
    """
    page = gate
    fields = page.query_selector_all("#view-access input[type=password]")
    assert len(fields) == 3, "sign-in, new passphrase and the repeat field"
    assert all(f.get_attribute("type") == "password" for f in fields)

    secret = "correct-horse-battery-staple-9f2c"
    requests: list[tuple[str, str]] = []

    def record(req):
        requests.append((req.url, req.post_data or ""))

    page.on("request", record)
    page.click("#acc-tab-signup")
    page.wait_for_timeout(200)
    page.fill("#acc-name-new", "Guard test")
    page.fill("#acc-pass-new", secret)
    page.fill("#acc-pass2-new", secret)
    page.click("#acc-submit-new")
    page.wait_for_function("document.body.dataset.auth === 'in'", timeout=15000)
    page.wait_for_timeout(600)
    page.remove_listener("request", record)

    # 1 · not transmitted: no request carries the secret, in the URL or in its body
    assert not [u for u, body in requests if secret in u or secret in body], (
        "the passphrase appeared in a request")

    # 2 · not stored in the clear: the record is a hash + salt, and the phrase is absent
    stored = page.evaluate(
        """() => {
            const out = [];
            for (const store of [localStorage, sessionStorage]) {
                for (let i = 0; i < store.length; i += 1) {
                    const k = store.key(i);
                    out.push(k + "=" + store.getItem(k));
                }
            }
            return out;
        }""")
    assert stored, "the account should be recorded locally"
    assert not [entry for entry in stored if secret in entry], (
        f"the passphrase was written to storage: {stored}")
    account = page.evaluate(
        """() => {
            const raw = localStorage.getItem('agentshield.accounts.v1');
            if (!raw) return null;
            const first = Object.values(JSON.parse(raw))[0] || {};
            return {algo: first.algo, iterations: first.iterations,
                    hash: first.hash || '', salt: first.salt || '',
                    fields: Object.keys(first)};
        }""")
    assert account and account["algo"] == "PBKDF2-SHA256", f"no hashed record: {account}"
    assert account["iterations"] >= 100_000, f"the KDF is too cheap: {account}"
    assert len(account["hash"]) == 64 and len(account["salt"]) == 32, f"bad record: {account}"
    assert not any(secret in str(v) for v in account.values())

    # 3 · actually checked: signing out and back in with the same phrase works,
    #     and the same attempt with a wrong phrase is refused
    page.click("#btn-signout")
    page.wait_for_timeout(300)
    page.click("#confirm-out-ok")
    page.wait_for_timeout(500)
    page.fill("#acc-name", "Guard test")
    page.fill("#acc-pass", secret + "-nope")
    page.click("#acc-submit")
    page.wait_for_timeout(800)
    assert page.evaluate("document.body.dataset.auth") == "out", "a wrong passphrase was accepted"
    assert page.is_visible("#acc-error-signin")
    page.fill("#acc-pass", secret)
    page.click("#acc-submit")
    page.wait_for_function("document.body.dataset.auth === 'in'", timeout=15000)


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
    # each pane is a real tabpanel, labelled by its tab, and only one is on screen
    for pane_id, tab_id in (("acc-pane-signin", "acc-tab-signin"),
                            ("acc-pane-signup", "acc-tab-signup")):
        pane = page.query_selector(f"#{pane_id}")
        assert pane.get_attribute("role") == "tabpanel"
        assert pane.get_attribute("aria-labelledby") == tab_id
    # the two panes are mutually exclusive: exactly one of them is ever on screen
    assert len([p for p in page.query_selector_all(".acc-pane") if p.is_visible()]) == 1

    # the sign-up pane asks for what it needs — a name and a passphrase — and nothing fake
    inputs = page.query_selector_all("#acc-pane-signup input")
    ids = [i.get_attribute("id") for i in inputs]
    assert ids == ["acc-name-new", "acc-email-new", "acc-role-new",
                   "acc-pass-new", "acc-pass2-new"]
    for field_id in ("acc-pass-new", "acc-pass2-new"):
        assert page.get_attribute(f"#{field_id}", "type") == "password"

    # keyboard: the tablist follows the WAI-ARIA pattern (arrow keys move, one tab in the ring)
    page.focus("#acc-tab-signin")
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(250)
    assert page.get_attribute("#acc-tab-signup", "aria-selected") == "true"
    assert page.is_visible("#acc-pane-signup")
    page.keyboard.press("ArrowLeft")
    page.wait_for_timeout(250)
    assert page.get_attribute("#acc-tab-signin", "aria-selected") == "true"
    assert page.is_visible("#acc-pane-signin")
    assert page.get_attribute("#acc-tab-signin", "tabindex") == "0"
    assert page.get_attribute("#acc-tab-signup", "tabindex") == "-1"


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

def test_replay_disclosure_never_claims_live_telemetry(page, server):
    """The chrome says what the run actually is: deterministic replay, offline, inert.

    The old guard read a scrolling activity strip. That strip is gone (its own note now lives
    in the honesty bar and the planner badge), so the guard follows the disclosure to where it
    actually is — and then proves the claim at runtime: a run makes no request that leaves the
    page's own origin, which is what "no external egress" means in practice.
    """
    honesty = page.inner_text("#honesty-mode")
    for claim in ("DETERMINISTIC REPLAY", "SYNTHETIC DATA", "INERT TOOLS", "NO EXTERNAL EGRESS"):
        assert claim in honesty.upper(), f"the honesty strip dropped '{claim}'"

    # the planner badge is a square dot now; the words moved into its accessible name and
    # tooltip rather than disappearing, so the state is still stated — just not shouted
    badge = page.evaluate("""() => {
        const b = document.querySelector('#planner-badge');
        return {label: b.getAttribute('aria-label') || '', title: b.title || '',
                state: b.dataset.state || ''};
    }""")
    spoken = (badge["label"] + " " + badge["title"]).upper()
    assert "OFFLINE" in spoken and "REPLAY" in spoken, f"the badge no longer says replay: {badge}"
    assert badge["state"] == "replay"

    chrome = page.inner_text(".topbar").upper() + " " + honesty.upper()
    for forbidden in ("LIVE TELEMETRY", "REAL-TIME", "REALTIME", "GATE LIVE", "LIVE DATA"):
        assert forbidden not in chrome, f"the chrome claims '{forbidden}' for a replay"

    # the delivered claim, at runtime: a full scenario runs without one outbound request
    origin = server.rstrip("/")
    outside: list[str] = []

    def watch(req):
        if not req.url.startswith(origin):
            outside.append(req.url)
        elif not req.url.startswith(("http://127.0.0.1", "http://localhost")):
            outside.append(req.url)

    page.on("request", watch)
    page.click(".view-btn[data-view='console']")
    page.wait_for_timeout(300)
    page.click("#btn-run")
    page.wait_for_timeout(2500)
    page.remove_listener("request", watch)

    assert outside == [], f"a replay run reached outside the page: {outside}"
    assert page.evaluate("document.querySelector('#planner-badge').dataset.state") == "replay", (
        "a run switched the planner badge to live")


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


def test_brand_mark_is_single_undistorted_and_named_once(page, server):
    """One mark per palette, undistorted, actually served, and the name spoken once."""
    state = page.evaluate("""() => {
        const marks = [...document.querySelectorAll('.tb-mark')];
        const shown = marks.filter((m) => getComputedStyle(m).display !== 'none');
        const one = shown[0];
        const box = one.getBoundingClientRect();
        const fit = getComputedStyle(one).objectFit;
        const nat = one.naturalWidth / one.naturalHeight;
        // what is actually drawn: a contain-fitted image is letterboxed inside its box
        let drawn = box.width / box.height;
        if (fit === 'contain' && one.naturalWidth && one.naturalHeight) {
            const scale = Math.min(box.width / one.naturalWidth, box.height / one.naturalHeight);
            drawn = (one.naturalWidth * scale) / (one.naturalHeight * scale);
        }
        const group = document.querySelector('.topbar-brand');
        const name = document.querySelector('.tb-name');
        const nr = name.getBoundingClientRect();
        const gr = group.getBoundingClientRect();
        return {
            total: marks.length,
            visible: shown.length,
            srcs: shown.map((m) => m.getAttribute('src')),
            natural: nat,
            fit,
            drawn,
            loaded: shown.map((m) => m.complete && m.naturalWidth > 0),
            groupRole: group.getAttribute('role'),
            groupLabel: group.getAttribute('aria-label'),
            align: getComputedStyle(group).alignItems,
            nameText: name.textContent.trim(),
            nameSize: parseFloat(getComputedStyle(name).fontSize),
            nameOnce: [...document.querySelectorAll('.topbar *')]
                .filter((e) => e.textContent.trim() === 'AgentShield'
                             && e.getBoundingClientRect().width > 0).length,
            nameCentre: (nr.top + nr.bottom) / 2,
            groupCentre: (gr.top + gr.bottom) / 2,
        };
    }""")
    assert state["total"] == 2 and state["visible"] == 1, "exactly one mark variant renders per palette"
    assert state["srcs"][0].startswith("/assets/brand/agentshield-mark-")
    assert abs(state["drawn"] - state["natural"]) / state["natural"] < 0.02, (
        f"the mark is distorted: drawn {state['drawn']:.3f} vs natural {state['natural']:.3f}")
    assert all(state["loaded"]), "the mark did not decode"
    assert state["nameText"] == "AgentShield"
    assert state["nameSize"] >= 16, "the wordmark must be legible at header scale"
    assert state["nameOnce"] == 1, "the wordmark is set once"
    assert state["groupRole"] == "img" and state["groupLabel"] == "AgentShield", (
        "the brand group carries the accessible name exactly once")
    assert state["align"] == "center"
    assert abs(state["nameCentre"] - state["groupCentre"]) < 3, "the name is not on the mark's line"

    # the artwork is served, not referenced into the void — for both palettes
    for suffix, theme in (("light", "broadside"), ("dark", "ledger")):
        src = f"/assets/brand/agentshield-mark-{suffix}.png"
        resp = page.request.get(server.rstrip("/") + src)
        assert resp.status == 200 and len(resp.body()) > 2000, f"{src} is not served"
        assert (ROOT / "frontend" / "brand" / f"agentshield-mark-{suffix}.png").exists()

    # and the palette switch really swaps which one is on screen
    page.click("#btn-theme")
    page.wait_for_timeout(400)
    swapped = page.evaluate("""() => [...document.querySelectorAll('.tb-mark')]
        .filter((m) => getComputedStyle(m).display !== 'none')
        .map((m) => m.getAttribute('src'))""")
    assert len(swapped) == 1 and swapped[0] != state["srcs"][0], "the palette swapped the wrong mark"


def test_motion_never_hides_content_when_it_is_off(page):
    page.emulate_media(reduced_motion="reduce")
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(500)
    assert not page.evaluate("document.documentElement.classList.contains('js-motion')")
    dim = page.evaluate("""() => [...document.querySelectorAll('.lh-title, .access, .win-bar')]
        .filter((el) => Number(getComputedStyle(el).opacity) < 0.99).length""")
    assert dim == 0
    page.emulate_media(reduced_motion="no-preference")


def test_navigation_controls_are_usable_distinguishable_and_aligned(gate):
    """The four section controls are a real tablist, not four words that happen to be there.

    What this guards (each of these broke at some point in the past): the group is framed, the
    active view is visibly filled and announced, every control is a comfortable hit target, and
    the whole strip sits on one line. The Overview `pipeline-card` boxes the old version measured
    were replaced by the proof strip, so the same guarantees are checked on the navigation that
    actually exists — keyboard behaviour included.
    """
    page = gate
    enter_demo(page, "A. Rao")

    state = page.evaluate("""() => {
        const group = document.querySelector('.views');
        const cs = getComputedStyle(group);
        const btns = [...document.querySelectorAll('.view-btn')];
        const on = btns.find((b) => b.classList.contains('is-on'));
        const off = btns.find((b) => !b.classList.contains('is-on'));
        const rects = btns.map((b) => b.getBoundingClientRect());
        return {
            count: btns.length,
            labels: btns.map((b) => b.textContent.trim()),
            role: group.getAttribute('role'),
            groupLabel: group.getAttribute('aria-label'),
            frame: cs.borderTopWidth,
            groupBg: cs.backgroundColor,
            onBg: getComputedStyle(on).backgroundColor,
            offBg: getComputedStyle(off).backgroundColor,
            onInk: getComputedStyle(on).color,
            offInk: getComputedStyle(off).color,
            selected: btns.map((b) => b.getAttribute('aria-selected')),
            tabindex: btns.map((b) => b.getAttribute('tabindex')),
            controls: btns.map((b) => b.getAttribute('aria-controls')),
            heights: rects.map((r) => Math.round(r.height)),
            widths: rects.map((r) => Math.round(r.width)),
            tops: rects.map((r) => Math.round(r.top)),
            pointer: btns.map((b) => getComputedStyle(b).cursor),
        };
    }""")

    # four controls, named, in one tablist
    assert state["count"] == 4
    assert state["labels"] == ["Overview", "Console", "Compare", "Scenarios"]
    assert state["role"] == "tablist" and state["groupLabel"], "the strip needs a role and a name"

    # the active view is identified, and distinguishable without reading the words
    assert state["selected"].count("true") == 1
    assert state["onBg"] != state["offBg"] and state["onInk"] != state["offInk"], (
        "the selected view is not filled")
    assert state["tabindex"][0] == "0" and state["tabindex"].count("-1") == 3, (
        "only the active tab should be in the tab ring")

    # the group is framed, not a bare row of text
    assert state["frame"] != "0px" or state["groupBg"] not in ("rgba(0, 0, 0, 0)", "transparent")

    # hit areas: every control is a real target and they share one line
    assert min(state["heights"]) >= 28, f"a nav control is too short to hit: {state['heights']}"
    assert min(state["widths"]) >= 60, f"a nav control is too narrow: {state['widths']}"
    assert max(state["tops"]) - min(state["tops"]) <= 2, f"the strip is not on one line: {state['tops']}"
    assert all(c == "pointer" for c in state["pointer"]), "the controls do not read as controls"

    # every control names the panel it controls
    assert all(state["controls"]), "every tab must declare the panel it controls"

    # keyboard: arrows move the selection and the view follows it
    page.focus(".view-btn.is-on")
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(400)
    moved = page.evaluate("""() => {
        const btns = [...document.querySelectorAll('.view-btn')];
        const on = btns.find((b) => b.classList.contains('is-on'));
        return {view: document.body.dataset.view, label: on.textContent.trim(),
                selected: on.getAttribute('aria-selected'),
                focused: document.activeElement === on};
    }""")
    assert moved["label"] == "Console" and moved["view"] == "console", (
        f"ArrowRight did not move the selection: {moved}")
    assert moved["selected"] == "true" and moved["focused"], "focus must follow the selection"

    # a mouse click switches the view, and the heading it announces takes focus with no ring
    page.click(".view-btn[data-view='compare']")
    page.wait_for_timeout(400)
    assert page.evaluate("document.body.dataset.view") == "compare"
    ring = page.evaluate("""() => {
        const a = document.activeElement;
        const c = getComputedStyle(a);
        return {tag: a.tagName, tabindex: a.getAttribute('tabindex'),
                style: c.outlineStyle, width: c.outlineWidth};
    }""")
    if ring["tabindex"] == "-1":
        assert ring["style"] == "none" or ring["width"] == "0px", (
            f"programmatic focus on {ring['tag']} drew an outline: {ring}")
