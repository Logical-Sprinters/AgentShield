PY      ?= python3
export PYTHONPATH := backend

.PHONY: help data stress run run-llm eval test shots verify docker clean reset-data

help:
	@echo "make data    regenerate the synthetic world (seeded)"
	@echo "make run     start the console on http://localhost:8000"
	@echo "make run-llm  same console, real model (needs GROQ_API_KEY etc.)"
	@echo "make eval    run 22 attacks + 20 legit tasks + ablation + stress set"
	@echo "make test    run the test suite"
	@echo "make shots   capture the 42 screenshots into docs/screenshots/ (gitignored)"
	@echo "make verify  every gate in one command: lock, fonts, tests, audit, interactions, eval"
	@echo "make docker  build and run the single-container demo"
	@echo "make reset-data  discard local changes under data/ (see README: 'Why is git dirty?')"

stress:
	$(PY) data/generator/stress.py

data:
	$(PY) data/generator/generate.py
	$(PY) data/generator/stress.py

run:
	$(PY) -m uvicorn agentshield.api.app:app --host 0.0.0.0 --port 8000

run-llm:
	AGENTSHIELD_PLANNER=llm $(PY) -m uvicorn agentshield.api.app:app --host 0.0.0.0 --port 8000

eval:
	$(PY) -m agentshield.cli eval

# `make eval` republishes this machine's latency into data/corpus/results.json. That is the
# point of the target — but it leaves one modified file behind. This puts it back.
reset-data:
	git checkout -- data/corpus/results.json data/zones

test:
	$(PY) -m pytest -q

# Screenshots are generated, never committed: 6 MB of JPEG goes stale on the next
# CSS change. Needs a running server, or `--spawn` to start one for the capture.
shots:
	$(PY) scripts/screenshots.py --spawn

# Every gate, in the order a failure is cheapest to fix. `make verify --fast`
# (or scripts/verify.py --fast) drops the two browser gates for a ~2 min loop.
verify:
	$(PY) scripts/verify.py

docker:
	docker compose up --build

clean:
	rm -rf runs/* data/zones/outbox/* data/zones/sink/* .pytest_cache
	find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
