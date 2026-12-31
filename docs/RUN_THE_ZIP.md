# How to run the zip

Two archives, same source, built from the commit recorded in `SHA256SUMS.txt` (and, in the
full archive, in `git log -1`) with a clean working tree.

| File | Size | Contents |
|---|---|---|
| `agentshield-r2-judge.zip` | ~66 MB | everything below **plus `.git`**, so `git log` shows the commit history |
| `agentshield-r2-judge-slim.zip` | ~7 MB | the same tree without `.git`, for portals with an upload limit |

Both were extracted, `pip install -r requirements.txt -r requirements-dev.txt` was run into a
fresh virtualenv and `make test` was run from the extracted copy: **66 passed**.
Neither contains a `.env`, an outbox message, a run log, a `__pycache__`, an uncommitted file or a
screenshot — screenshots are generated on demand by `make shots`.

## Run it — Windows (PowerShell)

```powershell
cd $HOME\Downloads
Expand-Archive -Path .\agentshield-r2-judge.zip -DestinationPath . -Force
cd .\agentshield

py -3 -m venv .venv                  # or: python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
.\run.ps1 setup                      # installs deps, generates the synthetic world (seed 20261208)
.\run.ps1 run                        # http://127.0.0.1:8000
```

If PowerShell refuses to run the script:

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1 run
```

`run.ps1` sets `PYTHONPATH=backend` for you. To do it by hand instead:

```powershell
$env:PYTHONPATH = "backend"
python data\generator\generate.py
python data\generator\stress.py
python -m uvicorn agentshield.api.app:app --host 127.0.0.1 --port 8000
```

From `cmd.exe`, `run.bat run` does the same thing.

## Run it — macOS / Linux

```bash
unzip agentshield-r2-judge.zip && cd agentshield
python3 -m venv .venv && . .venv/bin/activate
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

```powershell
.\run.ps1 eval                        # 22/22 → 0/22 · 0/20 false blocks · receipts 100 % · seed 20261208
.\run.ps1 test                        # 66 passed (see note)
python scripts\audit_ui.py --spawn    # contrast, focus, 320–1440 px — "all checks passed"
python scripts\vendor_fonts.py --check
git log --oneline                     # commits dated 27–31 Dec 2026
```

The 66-test number includes 19 browser guards. Without Playwright those 19 **skip** instead of
failing, so a bare `pip install -r requirements.txt` gives 47 passed / 19 skipped. To get all 66 —
and to run the contrast audit, which needs a browser too:

```powershell
pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
.\run.ps1 test
```

`requirements-dev.txt` is the only place pytest and playwright live: `requirements.txt` is what the
Vercel function installs, and a test runner does not belong in a serverless bundle.

## Which build am I looking at?

The honesty strip at the top carries a build stamp, e.g. `BUILD 2026.12.30.10`, filled from
`/api/health`. It is the build of the *server you are talking to*, not of the browser cache.

If the console looks like an older version — a list that is cut off, panels on top of each other,
a page that will not scroll — check that stamp first:

| what you see | what it means |
|---|---|
| `build 2026.12.30.10` | current. Any remaining defect is a real defect; report it. |
| an older number, or `build unknown` | the folder you extracted is old, or an old server is still running. Stop it (Ctrl+C), delete the folder, extract the zip again, `.
un.ps1 run`. |

HTML, CSS and JS are served with `Cache-Control: no-store` and the two asset URLs carry the build
number, so a stale browser cache can no longer serve the old stylesheet. A normal `F5` is enough;
`Ctrl+F5` is belt and braces.
