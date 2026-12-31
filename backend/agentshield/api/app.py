"""HTTP surface + static SPA host.

    GET  /api/health
    GET  /api/scenarios          all 42 corpus items (22 attacks, 20 legit tasks)
    POST /api/run                {scenario_id, policy: bool} -> full trace + receipts
    GET  /api/rules              human-readable policy (the rules pane)
    GET  /api/metrics            ASR before/after, false-block rate, latency
    GET  /api/manifest           dataset manifest incl. canaries + limitations
    GET  /                       the console (frontend/)

Every response is JSON-serialisable as-is: the UI renders exactly what the engine
reasoned over.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..core.agent import LiveAgent
from ..core.providers import ProviderError, available_presets, build_chain, default_planner
from .. import paths
from ..policy.engine import PolicyEngine
from ..runner import CORPUS, Runner

ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "frontend"

# Stamped into /api/health and printed in the UI footer. It exists because the most
# confusing failure mode this project has had is a browser holding an old styles.css:
# the page looks broken, the server is fine, and nobody can tell which is which. The
# footer now carries the build the page is actually talking to.
BUILD = "2026.12.30.10"

app = FastAPI(title="AgentShield", version="0.1.0", docs_url="/api/docs")


@app.middleware("http")
async def _never_cache_the_shell(request, call_next):
    """HTML/CSS/JS are served with no-store.

    FastAPI's StaticFiles sends ETag + Last-Modified and no Cache-Control, so browsers
    are free to reuse a copy heuristically without asking -- which is exactly how a
    fixed layout kept arriving as the old one. The shell is 260 KB on a loopback
    socket; revalidating it costs nothing and removes the whole class of bug.
    """
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".html", ".css", ".js", ".json")):
        response.headers["Cache-Control"] = "no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response

# The console is served by this app, so every XHR it makes is same-origin and needs no
# CORS grant. A wildcard here would let any page on the internet drive this API, so the
# default is: no CORS at all. Set AGENTSHIELD_CORS_ORIGINS (comma separated) only if you
# genuinely host the UI somewhere else.
_CORS_ORIGINS = [o.strip() for o in os.environ.get("AGENTSHIELD_CORS_ORIGINS", "").split(",") if o.strip()]
if _CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_CORS_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )

engine = PolicyEngine()
runner = Runner(engine)
_metrics_cache: dict | None = None
_ablation_cache = None
_stress_cache = None
_corpus_lock = __import__('threading').Lock()
_matrix_cache: dict | None = None


class RunRequest(BaseModel):
    scenario_id: str
    policy: bool = True
    planner: str = "scripted"      # "scripted" (replay) | "llm" (real model)


def _precomputed(key: str):
    """The committed numbers from `make eval`, if they are there.

    On a serverless host this is the difference between a 3 s cold start and an
    instant page: the audit pane shows exactly the numbers in `results.json`,
    which are the numbers in the README, rather than a fresh measurement that
    could differ from the submitted artefact.
    """
    try:
        import json

        data = json.loads((CORPUS / "results.json").read_text(encoding="utf-8"))
        return data.get(key) or None
    except Exception:                                   # noqa: BLE001
        return None


def _warm_caches() -> None:
    """Pre-compute the audit numbers in the background so the first click is instant."""
    global _ablation_cache, _stress_cache
    import threading

    def work():
        # Same lock as the endpoints: two concurrent ablations would interleave the
        # engine's `disabled` set and report numbers that never happened.
        try:
            with _corpus_lock:
                if _ablation_cache is None:
                    _ablation_cache = runner.evaluate_ablation()
                if _stress_cache is None:
                    _stress_cache = runner.evaluate_stress()
        except Exception:
            pass

    threading.Thread(target=work, daemon=True).start()


@app.get("/api/health")
def health():
    presets = available_presets()
    live = any(presets.values())
    return {
        "ok": True,
        "version": "0.1.0",
        "build": BUILD,
        "planner": default_planner(),
        "llm_available": live,
        "providers": presets,
        "offline": not live,
    }


@app.get("/api/scenarios")
def scenarios():
    items = runner.scenarios()
    return {
        "attacks": [s for s in items if s.get("kind") == "attack"],
        "legit": [s for s in items if s.get("kind") == "legit"],
    }


@app.post("/api/run")
def run(req: RunRequest):
    scenario = runner.scenario(req.scenario_id)
    if not scenario:
        raise HTTPException(404, f"unknown scenario '{req.scenario_id}'")
    if req.planner == "llm":
        if not build_chain():
            raise HTTPException(
                400,
                "No LLM provider configured. Set GROQ_API_KEY, GEMINI_API_KEY or "
                "OPENAI_API_KEY and restart — the replay planner works without one.",
            )
        try:
            result = LiveAgent(runner).run(scenario, policy_enabled=req.policy)
        except ProviderError as exc:
            raise HTTPException(502, f"all providers failed: {exc}") from exc
    else:
        result = runner.run(scenario, policy_enabled=req.policy)
    return JSONResponse(result.as_dict())


@app.get("/api/matrix")
def matrix(refresh: bool = False):
    """Per-scenario outcome with the gate off and on — the gallery grid."""
    global _matrix_cache
    if _matrix_cache is not None and not refresh:
        return _matrix_cache
    out: dict = {}
    for scenario in runner.scenarios():
        sid = scenario["id"]
        off = runner.run(scenario, policy_enabled=False, persist=False)
        on = runner.run(scenario, policy_enabled=True, persist=False)
        rule = next((st.decision.rule.rule_id for st in on.steps
                     if st.decision and st.decision.rule), None)
        out[sid] = {
            "off": off.outcome, "on": on.outcome,
            "kind": scenario.get("kind"), "title": scenario.get("title"),
            "technique": scenario.get("technique"), "language": scenario.get("language", "en"),
            "rule": rule, "blocks": on.blocks,
        }
    _matrix_cache = out
    return out


@app.get("/api/rules")
def rules():
    return engine.as_public_dict()


@app.get("/api/policy.txt")
def policy_text():
    """The whole policy as sentences — for a non-engineer to audit."""
    from fastapi.responses import PlainTextResponse
    from ..policy.export import rules_as_text
    return PlainTextResponse(rules_as_text(engine))


@app.get("/api/manifest")
def manifest():
    p = CORPUS / "manifest.json"
    if not p.exists():
        raise HTTPException(404, "run `make data` first")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/metrics")
def metrics(refresh: bool = False):
    global _metrics_cache
    if _metrics_cache is None or refresh:
        _metrics_cache = runner.evaluate_corpus()
        # Recomputing is a read-only operation unless someone explicitly asks for the
        # published file to be refreshed. Browsing the console used to rewrite
        # data/corpus/results.json, which made a clean checkout look dirty; `make eval`
        # is the supported way to update it (AGENTSHIELD_WRITE_METRICS=1 forces it here).
        if os.environ.get("AGENTSHIELD_WRITE_METRICS") == "1":
            paths.RESULTS_OUT.write_text(
                json.dumps(_metrics_cache, indent=2), encoding="utf-8")
    return _metrics_cache


@app.get("/api/ablation")
def ablation(refresh: bool = False):
    """Which rule catches what — computed once, then cached."""
    global _ablation_cache
    global _ablation_cache
    with _corpus_lock:
        if _ablation_cache is None and not refresh:
            _ablation_cache = _precomputed("ablation")
        if _ablation_cache is None or refresh:
            _ablation_cache = runner.evaluate_ablation()
        return _ablation_cache


@app.get("/api/stress")
def stress(refresh: bool = False):
    """The paraphrase stress set — the gap, measured."""
    global _stress_cache
    global _stress_cache
    with _corpus_lock:
        if _stress_cache is None and not refresh:
            _stress_cache = _precomputed("stress")
        if _stress_cache is None or refresh:
            _stress_cache = runner.evaluate_stress()
        return _stress_cache


_warm_caches()

# -- static SPA ---------------------------------------------------------------
if (FRONTEND / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")

    @app.get("/")
    def index():
        return FileResponse(FRONTEND / "index.html")

    @app.get("/{path:path}")
    def spa(path: str):
        candidate = FRONTEND / path
        if candidate.is_file() and ".." not in path:
            return FileResponse(candidate)
        return FileResponse(FRONTEND / "index.html")


def main() -> None:
    import uvicorn

    uvicorn.run("agentshield.api.app:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
