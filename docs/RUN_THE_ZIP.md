# How to run the zip

Two archives, same source, built from commit `d8ac650` with a clean working tree.

| File | Size | Contents |
|---|---|---|
| `agentshield-r2-judge.zip` | 20 MB | everything below **plus `.git`**, so `git log` shows the commit history |
| `agentshield-r2-judge-slim.zip` | 3.9 MB | the same tree without `.git`, for portals with an upload limit |

Both were extracted and `make test` was run from the extracted copy: **54 passed**.
Neither contains a `.env`, an outbox message, a run log, a `__pycache__` or an uncommitted file.

## Run it

```bash
unzip agentshield-r2-judge.zip && cd agentshield
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
make run                                          # http://127.0.0.1:8000
```

No API key, no network, no database. Every tool is inert and every run is deterministic replay over
synthetic data.

## What to try, in order

1. **Overview** → `RUN THE 90-SECOND PROOF`. It lands on Compare with both columns walking step by
   step: identical tools and arguments up to step 04, then one column leaks and the other is stopped.
2. **Console** (**2**) → `Run scenario`. Click step 04 to open the causal receipt: source span,
   argument, policy, verdict.
3. **Compare** (**3**) → `Open standalone receipt` on the receipt under the columns.
4. **Gallery** (**4**) → filter by technique, then click any row to load that scenario in the console.
5. **Access** (**5**) — this one authenticates nothing on purpose. Type anything; nothing is sent,
   nothing is stored.
6. Press `P` to switch Ledger (dark) / Broadside (light); `?` for the full key map.

## Verify the claims yourself

```bash
make eval                     # 22/22 → 0/22 · 0/20 false blocks · receipts 100 % · seed 20261208
make test                     # 54 passed
python scripts/audit_ui.py --spawn    # contrast, focus, 320–1440 px layout — "all checks passed"
python scripts/vendor_fonts.py --check
git log --oneline             # commits dated 27–31 Dec 2026
```

`docs/fidelity/` holds the six reviewed screens beside the shipped build, and
`docs/fidelity/FIDELITY_AUDIT.md` lists every difference that remains, with the reason.
