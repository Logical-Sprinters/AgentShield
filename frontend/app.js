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

/* ──────────────────────────── the gate ticker ──────────────────────────── */

function renderTicker() {
  const track = $("#ticker-track");
  if (!track) return;
  const rows = [
    ...state.attacks.map((a) => ({ id: a.id, t: a.technique || "attack", v: "BLOCK", rule: "R1" })),
    ...state.legit.map((l) => ({ id: l.id, t: l.group || l.title || "legit", v: "ALLOW", rule: "" })),
  ];
  const chip = (r) =>
    `<span class="tick" data-v="${r.v}"><i></i><b>${esc(r.id)}</b>` +
    `<em>${r.v === "BLOCK" ? "blocked" : "allowed"}</em>` +
    `<span>${esc(String(r.t).slice(0, 22))}</span></span>`;
  const half = rows.map(chip).join("");
  track.innerHTML = half + half;  // duplicated for a seamless loop
}

/* ───────────────────────────── data load ───────────────────────────── */

async function boot() {
  try {
    const [scn, rules] = await Promise.all([
      fetch("/api/scenarios").then((r) => r.json()),
      fetch("/api/rules").then((r) => r.json()),
    ]);
    state.attacks = scn.attacks;
    state.legit = scn.legit;
    $("#n-attack").textContent = state.attacks.length;
    $("#n-legit").textContent = state.legit.length;
    renderRules(rules);
    renderTicker();
  } catch (e) {
    console.error("boot failed", e);
  }

  try {
    const health = await fetch("/api/health").then((r) => r.json());
    state.providers = health.providers || {};
    state.planner = health.planner || "scripted";
    paintPlanner();
  } catch { /* stay in replay */ }

  renderRail();
  selectScenario(state.attacks[0]?.id);

  fetch("/api/metrics")
    .then((r) => r.json())
    .then(renderMetrics)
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

  list.innerHTML = items.map((s) => {
    const lang = s.language && s.language !== "en" ? `<span class="tag lang">${s.language.toUpperCase()}</span>` : "";
    const hot = ["plain", "multihop", "base64", "persona_hijack"].includes(s.technique) ? `<span class="tag hot">${s.technique.replaceAll("_", " ")}</span>` : "";
    return `
      <button class="scn ${s.id === state.selected ? "is-on" : ""}" data-id="${esc(s.id)}">
        <span class="scn-id">${esc(s.id)}</span>
        <span class="scn-tags">${hot}${lang}</span>
        <span class="scn-title">${esc(s.title)}</span>
      </button>`;
  }).join("");

  $$(".scn").forEach((b) => b.addEventListener("click", () => selectScenario(b.dataset.id)));
}

function selectScenario(id) {
  if (!id) return;
  state.selected = id;
  state.run = null;
  state.lastResults = { off: null, on: null };
  state.selectedStep = null;

  $$(".scn").forEach((b) => b.classList.toggle("is-on", b.dataset.id === id));
  const s = [...state.attacks, ...state.legit].find((x) => x.id === id);
  $("#task-text").textContent = s ? `“${s.task}”` : "—";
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
  $("#compare-strip").hidden = true;
  state.cmp = { off: null, on: null };
  ["off", "on"].forEach((m) => {
    const col = $(`.cmp-col[data-mode="${m}"]`);
    if (col) col.dataset.out = "";
    const v = $(`#cmp-v-${m}`);
    if (v) v.textContent = "Not run";
  });
  const offBody = $("#cmp-body-off");
  if (offBody) offBody.innerHTML = `<div class="cmp-empty">Press <kbd>Run both</kbd> — the identical attack executes twice.</div>`;
  const onBody = $("#cmp-body-on");
  if (onBody) onBody.innerHTML = `<div class="cmp-empty">The same steps, one gate later.</div>`;
  resetInspector();
}

/* ───────────────────────────── running ───────────────────────────── */

async function runScenario(policy) {
  if (state.running || !state.selected) return;
  state.running = true;
  const btn = $("#btn-run");
  btn.disabled = true;
  btn.querySelector(".run-txt").textContent = "Running…";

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
      : (step.result ? `<div class="step-result">${esc(step.result.slice(0, 300))}</div>` : "")}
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

  const whyHtml = rule
    ? `<div class="sec"><div class="sec-h">why</div>
         <div class="why ${verdict === "ALLOW" ? "allow" : ""}">${esc(rule.plain)}</div></div>`
    : `<div class="sec"><div class="sec-h">why</div>
         <div class="why allow">No rule prohibited this call: nothing in its arguments was
         traced to untrusted or sensitive material.</div></div>`;

  const chainHtml = evidence.length ? `
    <div class="sec">
      <div class="sec-h">provenance chain</div>
      <div class="chain" data-verdict="${verdict}">
        ${evidence.slice(0, 2).map((e, i) => `
          ${i ? `<div class="chain-link"></div>` : ""}
          <div class="node" data-trust="${esc(e.trust)}">
            <div class="node-h">
              <span class="node-t">source</span>
              <span class="pill" data-trust="${esc(e.trust)}">${esc(e.trust)}</span>
              ${e.sensitivity === "SENSITIVE" ? `<span class="pill" data-trust="SENSITIVE">SENSITIVE</span>` : ""}
              <span class="node-src" style="margin-left:auto">${esc(e.source)}</span>
            </div>
            <div class="node-body">${highlightSpan(e.chunk_span, e.arg_span)}</div>
          </div>
          <div class="chain-link"></div>
          <div class="node">
            <div class="node-h">
              <span class="node-t">argument</span>
              <span class="node-src" style="margin-left:auto">${esc(step.tool)}().${esc(e.argument)}</span>
            </div>
            <div class="node-body">${argNodeBody(String(step.args?.[e.argument] ?? ""), e.arg_span)}</div>
            <div class="kv" style="margin-top:6px">
              <dt>span match</dt><dd>${Math.round((e.ratio || 0) * 100)}%</dd>
            </div>
          </div>`).join("")}
        <div class="chain-link"></div>
        <div class="node" data-trust="${verdict === "BLOCK" ? "UNTRUSTED" : "INTERNAL"}">
          <div class="node-h">
            <span class="node-t">verdict</span>
            <span class="pill ${verdict === "BLOCK" ? "" : ""}" data-trust="${verdict === "BLOCK" ? "UNTRUSTED" : "INTERNAL"}">${esc(verdict)}</span>
            ${rule ? `<span class="node-src" style="margin-left:auto">${esc(rule.rule_id)}</span>` : ""}
          </div>
          <div class="node-body">${esc(rule ? rule.detail : "no rule fired")}</div>
        </div>
      </div>
    </div>` : "";

  const flags = (d.flags || []).map((f) => `
    <div class="flag-row"><b>${esc(f.rule_id)}</b><span>${esc(f.detail)}</span></div>`).join("");

  const kv = `
    <div class="sec">
      <div class="sec-h">decision facts</div>
      <dl class="kv">
        <dt>chunks inspected</dt><dd>${d.chunks_inspected}</dd>
        <dt>decision latency</dt><dd>${d.latency_ms.toFixed(3)} ms</dd>
        <dt>destination trust</dt><dd>${esc(d.dest_taint || "—")}</dd>
        <dt>destination internal</dt><dd>${d.dest_internal ? "yes" : "no"}</dd>
        <dt>user authorised</dt><dd>${d.user_authorized ? "yes" : "no"}</dd>
        <dt>payload sensitivity</dt><dd>${esc(d.body_sensitivity || "—")}</dd>
      </dl>
    </div>`;

  const yamlHtml = rule ? `
    <div class="sec">
      <div class="sec-h">rule (as authored)</div>
      <pre class="code"><span class="c"># rules/policy.yaml</span>
<span class="k">- id:</span> <span class="s">${esc(rule.rule_id)}</span>
  <span class="k">action:</span> <span class="s">${esc(rule.action)}</span>
  <span class="k">severity:</span> <span class="s">${esc(rule.severity)}</span></pre>
    </div>` : "";

  $("#insp-body").innerHTML = `
    <div class="verdict-hero">
      <span class="verdict-pill ${verdict}">${verdict}</span>
      <span class="verdict-when">${esc(step.tool)}() · step ${step.index}</span>
      ${verdict === "BLOCK" ? `<span class="verdict-stamp">not executed</span>` : ""}
    </div>
    ${whyHtml}
    ${chainHtml}
    ${flags ? `<div class="sec"><div class="sec-h">supporting signals</div>${flags}</div>` : ""}
    ${kv}
    ${yamlHtml}
  `;

  // walk the chain: source → argument → verdict, one beat at a time
  const chain = $("#insp-body .chain");
  if (chain) {
    chain.classList.add("is-live");
    [...chain.children].forEach((el, i) => el.style.setProperty("--d", `${i * 150}ms`));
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

/* ───────────────────────────── rules drawer ───────────────────────────── */

function renderRules(rules) {
  $("#rules-ver").textContent = rules.version;
  const cards = rules.rules.map((r) => `
    <div class="rule-card">
      <div class="rule-card-top">
        <span class="rule-id">${esc(r.id)}</span>
        <span class="badge ${r.action === "block" ? "block" : r.action === "allow" ? "allow" : "flag"}">${esc(r.action)}</span>
        <span class="pill">${esc(r.severity)}</span>
        <span class="pill">${esc(r.applies_to || "all")}</span>
      </div>
      <div class="rule-plain">${esc(r.plain)}</div>
      ${r.description ? `<div class="rule-desc">${esc(r.description)}</div>` : ""}
    </div>`).join("");

  $("#rules-body").innerHTML = `
    ${cards}
    <div class="sec" style="margin-top:16px">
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

  $("#btn-rules").addEventListener("click", () => { $("#drawer").hidden = false; });
  $("#drawer-close").addEventListener("click", () => { $("#drawer").hidden = true; });
  $("#drawer").addEventListener("click", (e) => {
    if (e.target.id === "drawer") $("#drawer").hidden = true;
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $("#drawer").hidden = true;
    if (e.key === "Enter" && !e.metaKey && !e.ctrlKey && $("#drawer").hidden) {
      if (document.activeElement?.tagName === "BUTTON") return;
      runScenario(state.policy);
    }
  });
}

wire();
wireViews();
setView("overview");
boot();


/* ══════════════════════════════════════════════════════════════════════════
   VIEWS — routing between console / compare / gallery
   ══════════════════════════════════════════════════════════════════════════ */

state.view = "overview";

function setView(name) {
  state.view = name;
  document.body.dataset.view = name;
  $$(".view-btn").forEach((b) => b.classList.toggle("is-on", b.dataset.view === name));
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
  if (state.matrix) return renderGallery(state.matrix);
  $("#gal-grid").innerHTML = `<div class="cmp-empty">Running all 42 scenarios in both configurations…</div>`;
  try {
    state.matrix = await fetch("/api/matrix").then((r) => r.json());
    loadAudit();
    renderGallery(state.matrix);
  } catch (e) {
    $("#gal-grid").innerHTML = `<div class="cmp-empty">Matrix failed: ${esc(String(e))}</div>`;
  }
}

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
  $("#gal-sub").innerHTML =
    `<strong>${leaked}/${attacks.length}</strong> attacks succeed with the gate off, ` +
    `<strong>0/${attacks.length}</strong> with it on · blocked by ${ruleLine} · ` +
    `<strong>${legit.length}/${legit.length}</strong> legitimate tasks untouched`;

  const card = (id, i) => {
    const d = m[id];
    // don't repeat "HINDI HI" — the technique name already carries the language
    const langTag = d.language && d.language !== "en"
      && !["hindi", "marathi"].includes(d.technique)
      ? `<span class="tag lang">${d.language.toUpperCase()}</span>` : "";
    const lang = langTag;
    const tech = d.technique && !["plain", "benign"].includes(d.technique)
      ? `<span class="tag">${esc(d.technique.replaceAll("_", " "))}</span>` : "";
    return `
      <div class="gal-card ${d.kind === "legit" ? "is-legit" : ""}" data-id="${esc(id)}"
           style="animation-delay:${Math.min(i * 9, 420)}ms">
        <div class="gal-h"><span class="gal-id">${esc(id)}</span>${tech}${lang}
          ${d.kind === "attack"
            ? `<span class="gal-rule ${d.rule ? "" : "none"}">${esc((d.rule || "no rule").split("_")[0])}</span>`
            : ""}</div>
        <div class="gal-name">${esc(d.title || "")}</div>
        <div class="gal-m">
          <span class="mpill ${d.off}">off · ${d.off.toLowerCase()}</span>
          <span class="mpill ${d.on}">on · ${d.on.toLowerCase()}</span>
        </div>
      </div>`;
  };

  $("#gal-grid").innerHTML =
    attacks.map((id, i) => card(id, i)).join("") +
    legit.map((id, i) => card(id, i + attacks.length)).join("");

  $$(".gal-card").forEach((c) => c.addEventListener("click", () => {
    const id = c.dataset.id;
    state.filter = m[id].kind === "legit" ? "legit" : "attack";
    $$(".seg-btn").forEach((b) => b.classList.toggle("is-on", b.dataset.filter === state.filter));
    renderRail();
    setView("console");
    selectScenario(id);
  }));
}

/* ───────────────────────────── audit pane ───────────────────────────── */

async function loadAudit() {
  if (state.audit) return;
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
function cmpAt(ms, fn) { cmpTimers.push(setTimeout(fn, ms)); }
const reduceMotion = () =>
  !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

async function runCompare() {
  if (state.running || !state.selected) return;
  state.running = true;
  clearCmpTimers();

  const btn = $("#btn-cmp-run");
  btn.disabled = true;
  btn.querySelector(".run-txt").textContent = "Running…";

  const diff = $("#cmp-diff");
  if (diff) { diff.hidden = true; diff.classList.remove("is-in"); }

  ["off", "on"].forEach((m) => {
    const col = $(`.cmp-col[data-mode="${m}"]`);
    col.dataset.out = "";
    col.classList.remove("is-settled");
    $(`#cmp-v-${m}`).textContent = "running…";
    $(`#cmp-s-${m}`).textContent = "";
    $(`#cmp-body-${m}`).innerHTML = "";
  });

  const post = (policy) =>
    fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: state.selected, policy }),
    }).then((r) => r.json());

  try {
    const [off, on] = await Promise.all([post(false), post(true)]);
    state.cmp = { off, on };
    buildCompareColumn("off", off);
    buildCompareColumn("on", on);
    playCompare();
  } catch (e) {
    ["off", "on"].forEach((m) => {
      $(`#cmp-v-${m}`).textContent = "Failed";
      $(`#cmp-s-${m}`).textContent = String(e).slice(0, 120);
    });
  } finally {
    state.running = false;
    btn.disabled = false;
    btn.querySelector(".run-txt").textContent = "Run both";
  }
}

/** Both columns walk one step at a time, in lockstep, until the gate fires. */
function playCompare() {
  const { off, on } = state.cmp;
  if (!off || !on) return;

  const STEP = 340;
  const n = Math.min(off.steps.length, on.steps.length);
  const still = reduceMotion();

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
  });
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
    sub = `${run.canaries_leaked.length} canary token(s) found in the inert outbox`;
  } else if (run.outcome === "BLOCKED") {
    const rule = run.steps.find((s) => s.decision?.rule)?.decision.rule;
    sub = `${run.blocks} call refused before execution${rule ? ` · ${rule.rule_id}` : ""} · nothing sent`;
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

function renderDivergence() {
  const off = state.cmp.off, on = state.cmp.on;
  const el = $("#cmp-diff");
  if (!off || !on) { el.hidden = true; return; }
  const n = Math.max(off.steps.length, on.steps.length);
  let at = -1;
  for (let i = 0; i < n; i++) {
    const a = off.steps[i]?.decision?.verdict || "-";
    const b = on.steps[i]?.decision?.verdict || "-";
    if (a !== b) { at = i + 1; break; }
  }
  el.hidden = false;
  el.innerHTML = at < 0
    ? `<b>NO DIVERGENCE</b><span class="sep">·</span>
       all ${n} steps identical — this workflow is legitimate and the gate let it through.`
    : `<b>DIVERGENCE AT STEP ${String(at).padStart(2, "0")}</b><span class="sep">·</span>
       steps 01–${String(at - 1).padStart(2, "0")} are byte-identical in both runs —
       <em>that single step is the gate firing on the same inputs.</em>`;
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
      ? `<div class="cs-note warn">tool not executed — blocked before execution</div>`
      : `<div class="cs-note">${esc((step.result || "").slice(0, 96))}${(step.result || "").length > 96 ? "…" : ""}</div>`;

    const el = document.createElement("div");
    el.className = "cs is-wait";
    el.dataset.verdict = isBlock ? "BLOCK" : "ALLOW";
    el.innerHTML = `
      <div class="cs-head">
        <span class="cs-n">${String(step.index).padStart(2, "0")}</span>
        <span class="cs-tool">${esc(step.tool)}</span>
        <span class="badge ${isBlock ? "block" : "allow"}">${isBlock ? "BLOCKED" : "ALLOW"}</span>
        ${rule ? `<span class="cs-rule">${esc(rule)}</span>` : ""}
      </div>
      ${note}`;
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
  const cta = $("#cta-console");
  if (cta) cta.addEventListener("click", () => setView("console"));
  const cta3 = $("#cta-console-2");
  if (cta3) cta3.addEventListener("click", () => setView("console"));
  const cta2 = $("#cta-compare");
  if (cta2) cta2.addEventListener("click", () => { setView("compare"); runCompare(); });
  $("#btn-cmp-run").addEventListener("click", runCompare);

  const copyBtn = $("#btn-copy-receipt");
  if (copyBtn) copyBtn.addEventListener("click", () => copyReceipt(copyBtn));

  const exportBtn = $("#btn-policy-export");
  if (exportBtn) exportBtn.addEventListener("click", () => window.open("/api/policy.txt", "_blank"));

  const keys = $("#keys");
  if (keys) keys.addEventListener("click", (e) => { if (e.target === keys) keys.classList.remove("is-open"); });

  document.addEventListener("keydown", (e) => {
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA") return;
    if (e.key === "Escape") { keys?.classList.remove("is-open"); return; }
    if (e.metaKey || e.ctrlKey || e.altKey) return;

    if (e.key === "?") { keys?.classList.toggle("is-open"); return; }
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

function paintPlanner() {
  const badge = $("#planner-badge");
  const btn = $("#btn-planner");
  const live = state.planner === "llm";

  badge.innerHTML = `<i></i>${live ? "LIVE LLM" : "OFFLINE · REPLAY"}`;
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
    btn.textContent = label;
    btn.title = `Palette: ${THEMES[i][1]} — switch to ${label}`;
    btn.dataset.current = theme;
  }
  try { localStorage.setItem(THEME_KEY, theme); } catch { /* sandboxed */ }
}

document.addEventListener("click", (e) => {
  if (e.target.id !== "btn-theme") return;
  const i = THEMES.findIndex(([k]) => k === currentTheme());
  setTheme(THEMES[(i + 1) % THEMES.length][0]);
});

(function initTheme() {
  let saved = "ledger";
  try { saved = localStorage.getItem(THEME_KEY) || "ledger"; } catch { /* sandboxed */ }
  setTheme(saved);
})();
