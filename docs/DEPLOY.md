# Deploying the live demo

The submission survives without this — the repo runs offline in one command. But a live URL
is worth having, and there are three ways to get one. Ranked by how little can go wrong on
camera, not by novelty.

| Host | Fit | Catch |
|---|---|---|
| **Vercel** | best link, zero cost, one command | serverless: `/tmp` is the only writable path (already handled — see below) |
| **Render** | a real long-lived container, no cold-start cliff | free tier sleeps after 15 min |
| **HF Spaces** | free, always on, Docker | slowest cold start |

---

## Vercel

`vercel.json` and `api/index.py` are in the repo. Nothing to configure.

```powershell
npm i -g vercel
vercel login
vercel            # first deploy, answers a few questions, gives you a preview URL
vercel --prod     # the URL you put on the submission form
```

Vercel asks "In which directory is your code located?" — press Enter (repo root) — and
"Want to modify these settings?" — **No**. `vercel.json` already declares the function, the
included files and the rewrite that sends every path to the FastAPI app.

### Why serverless needed a code change (and what changed)

The tools are inert *by writing files*: `send_email` writes an `.eml` into `outbox/`, and a
canary in that file is how leakage is **proved** rather than asserted. Vercel's filesystem is
read-only except `/tmp`, so the first `send_email` would have raised
`OSError: Read-only file system` and the demo would have looked broken for a reason that has
nothing to do with policy.

`backend/agentshield/paths.py` now splits the two roots:

- `ROOT` — repo, **read-only**: frontend, corpus, `rules/policy.yaml`.
- `STATE` — writable: receipts (`runs/`), the inert `outbox/` and `sink/`.

State defaults to the repo for a normal checkout and to `/tmp/agentshield-state` when it detects
a serverless host (`VERCEL`, `AWS_LAMBDA_FUNCTION_NAME`, `K_SERVICE`) or a filesystem it cannot
write to. On first use it seeds the read-only zones into that directory. Override explicitly
with `AGENTSHIELD_STATE_DIR`.

Cost of that: **nothing is persisted between invocations.** Two judges clicking at once get two
independent sandboxes, which is what you want — one run cannot contaminate another's outbox.
Locally, receipts still land in `runs/` as before.

### Cold start

`/api/ablation` and `/api/stress` would cost ~3 s to compute. On a serverless host they are
served from the committed `data/corpus/results.json` instead — the same numbers printed by
`make eval` and quoted in the README, so the console cannot disagree with the submission.
Measured: **34 ms** instead of 3 400 ms. `?refresh=true` still recomputes for real.

Expect ~2–4 s on the very first request after idle while Python boots. Hit the URL once
before you record.

---

## Render (free tier, always-warm-ish)

1. Push the repo to GitHub.
2. Render → **New → Blueprint** → point at the repo. `render.yaml` is in the root.
3. First build takes ~3 minutes. Health check is `/api/health`.

Free instances sleep after 15 minutes idle; the first request afterwards takes ~30 s.

## Hugging Face Spaces (Docker)

1. New Space → **Docker** → blank template.
2. Copy the repo in and expose port **7860** (HF requires it):
   `CMD ["uvicorn", "agentshield.api.app:app", "--host", "0.0.0.0", "--port", "7860"]`
3. `PYTHONPATH=backend` as a Space variable.

## Local container

```powershell
docker build -t agentshield .
docker run -p 8000:8000 agentshield
```

---

## What not to do

- Do **not** put a provider key on a public deployment just to show "LIVE LLM". Replay mode is
  honest about what it is and cannot fail on camera. If you do add one, use a spend-capped key
  and say so in the video.
- Do **not** deploy a build whose `data/` was generated with a different seed than the numbers
  in the README. Deploy from the same commit you submitted.
- Do **not** run `vercel` from inside `docs/` or `backend/`. The root `vercel.json` is what
  makes the routing work.
