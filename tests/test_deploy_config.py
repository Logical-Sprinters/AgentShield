"""vercel.json is code: it is the one file that only fails on the host.

The first deploy of build 2026.12.30.8 died in `vercel build` with

    Invalid request: `functions.api/index.py.includeFiles` should be string.

because includeFiles was a JSON array. Nothing in the local test suite could see
that: uvicorn does not read vercel.json. These assertions are the cheapest place
to catch it, and they run in CI on every push.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "vercel.json"


def config() -> dict:
    return json.loads(CONFIG.read_text())


def test_vercel_json_is_valid_json_with_a_function_entry():
    data = config()
    assert "functions" in data, "no functions block: the deploy would not include the app"
    assert "api/index.py" in data["functions"], "the entrypoint key must match the file on disk"
    assert (ROOT / "api" / "index.py").is_file()


def test_include_files_is_a_glob_string_not_a_list():
    """The exact defect that failed the deploy."""
    fn = config()["functions"]["api/index.py"]
    assert "includeFiles" in fn, "without includeFiles the bundle is api/index.py alone"
    assert isinstance(fn["includeFiles"], str), (
        "Vercel requires a glob STRING here; a list fails `vercel build` with "
        "INVALID_VERCEL_CONFIG before anything is deployed"
    )
    assert fn["includeFiles"].strip(), "an empty glob includes nothing"


def test_include_files_covers_everything_the_app_reads_at_runtime():
    """Each directory the app opens at runtime must be inside the glob."""
    glob = config()["functions"]["api/index.py"]["includeFiles"]
    group = re.match(r"^\{([^}]+)\}", glob)
    assert group, f"expected a brace-expanded glob, got {glob!r}"
    for top in [t.strip() for t in group.group(1).split(",") if t.strip()]:
        assert (ROOT / top).is_dir(), f"includeFiles names {top}/ but there is no such directory"
    for needed in ("backend", "frontend", "data", "rules"):
        assert needed in group.group(1), f"{needed}/ must travel with the function"


def test_every_request_is_rewritten_to_the_function():
    rewrites = config().get("rewrites") or []
    assert any(r.get("destination") == "/api/index" for r in rewrites), (
        "nothing serves /styles.css, /app.js or the API without the catch-all rewrite"
    )


def test_vercelignore_keeps_local_artefacts_out_of_the_upload():
    lines = [ln.strip() for ln in (ROOT / ".vercelignore").read_text().splitlines()]
    keep = {ln for ln in lines if ln and not ln.startswith("#")}
    for pattern in ("runs/", "**/__pycache__/", "tests/", "*.zip"):
        assert pattern in keep, f"{pattern} should stay out of a public deployment"


def test_render_blueprint_builds_the_dockerfile_ci_tests():
    import yaml

    blueprint = yaml.safe_load((ROOT / "render.yaml").read_text())
    service = blueprint["services"][0]
    assert service["runtime"] == "docker", "the Docker path is the one CI verifies"
    assert (ROOT / service["dockerfilePath"]).is_file()
    assert service["healthCheckPath"] == "/api/health"
    env = {e["key"]: e.get("value") for e in service["envVars"]}
    assert env.get("AGENTSHIELD_PLANNER") == "scripted", "the deploy must not need a provider key"


def test_dockerfile_honours_the_port_a_host_assigns():
    """Render routes to $PORT; a hardcoded 8000 is a deploy that never answers."""
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "${PORT" in dockerfile, "CMD must expand $PORT"
    assert (ROOT / ".dockerignore").is_file(), "without it the 60 MB .git is uploaded every build"


def test_render_blueprint_does_not_pin_port():
    """Render assigns $PORT and proxies to it. Pinning it in the blueprint is a
    service that runs correctly and fails its health check anyway."""
    import yaml

    service = yaml.safe_load((ROOT / "render.yaml").read_text())["services"][0]
    keys = {e["key"] for e in service["envVars"]}
    assert "PORT" not in keys, "let Render own PORT — the Dockerfile already reads it"
