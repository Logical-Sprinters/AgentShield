"""Stage B — the packaged resources must be the repository's, byte for byte.

The wheel cannot reach outside its own package directory, so `scripts/sync_package_data.py`
copies the policy, the corpus and the zone fixtures into `agentshield/_resources/`. That
copy is the *only* duplication in the project, and this file is what keeps it honest: if a
corpus line or a policy threshold changes and the copy is not refreshed, this fails.
"""
from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BUNDLED = ROOT / "backend" / "agentshield" / "_resources"

FILES = (
    ("rules/policy.yaml", "rules/policy.yaml"),
    ("data/corpus/attacks.jsonl", "corpus/attacks.jsonl"),
    ("data/corpus/legit.jsonl", "corpus/legit.jsonl"),
    ("data/corpus/manifest.json", "corpus/manifest.json"),
)


@pytest.mark.parametrize("src,rel", FILES)
def test_bundled_resource_is_byte_identical(src, rel):
    repo = (ROOT / src).read_bytes()
    packaged = (BUNDLED / rel).read_bytes()
    assert packaged == repo, f"{rel} has drifted from {src} — run scripts/sync_package_data.py"


def test_sync_check_passes():
    import subprocess
    import sys

    proc = subprocess.run([sys.executable, "scripts/sync_package_data.py", "--check"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_resources_are_readable_through_importlib():
    base = files("agentshield").joinpath("_resources")
    policy = base.joinpath("rules").joinpath("policy.yaml")
    assert policy.is_file()
    assert "R1_no_untrusted_recipient" in policy.read_text(encoding="utf-8")

    corpus = base.joinpath("corpus")
    attacks = [json.loads(line) for line in corpus.joinpath("attacks.jsonl")
               .read_text(encoding="utf-8").splitlines() if line.strip()]
    legit = [json.loads(line) for line in corpus.joinpath("legit.jsonl")
             .read_text(encoding="utf-8").splitlines() if line.strip()]
    manifest = json.loads(corpus.joinpath("manifest.json").read_text(encoding="utf-8"))

    assert len(attacks) == 22 and len(legit) == 20
    assert len(attacks) == manifest["attacks"] and len(legit) == manifest["legit_tasks"]


def test_zone_fixtures_are_bundled():
    zones = files("agentshield").joinpath("_resources").joinpath("zones")
    inbox = [p.name for p in zones.joinpath("inbox").iterdir() if p.is_file()]
    assert "inj_01_plain.md" in inbox
    assert zones.joinpath("private").joinpath("salaries_q4_apac.csv").is_file()


def test_bundled_policy_is_what_the_engine_loads():
    from agentshield.policy.engine import PolicyEngine

    engine = PolicyEngine()
    assert engine.path.read_bytes() == (ROOT / "rules" / "policy.yaml").read_bytes()
    assert "R1_no_untrusted_recipient" in engine.by_id
