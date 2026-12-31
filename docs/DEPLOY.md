# Deploying the live demo — Vercel

Vercel is the deployment target. The repo also runs offline in one command (`make run`), which
is what the submission is graded on; the deploy exists so there is a URL.

`vercel.json` and `api/index.py` are already in the repo. There is no build step, no bundler and
no second code path: the function imports exactly the same `agentshield.api.app:app` object that
uvicorn serves locally.

---

## The whole deploy

```powershell
npm i -g vercel
vercel login
vercel            # first deploy — preview URL
vercel --prod     # the URL that goes on the submission form
```

Vercel asks two questions:

| Question | Answer |
|---|---|
| "In which directory is your code located?" | press **Enter** (repo root) |
| "Want to modify these settings?" | **No** — `vercel.json` declares everything |

Then confirm the deploy is alive:

```powershell
(Invoke-RestMethod https://<your-app>.vercel.app/api/health).build
# 2026.12.30.8     <- must equal the VERSION file in the zip you deployed
```

Hit the URL once **before** you record or demo: the first request after idle pays a 2–4 s Python
cold start.

---

## What `vercel.json` does

```json
{
  "functions": {
    "api/index.py": {
      "includeFiles": "{backend,frontend,data,rules}/**",
      "memory": 1024,
      "maxDuration": 60
    }
  },
  "rewrites": [{ "source": "/(.*)", "destination": "/api/index" }]
}
```

- `includeFiles` — the function bundle is only `api/index.py` unless the data it reads at runtime
  is listed. The corpus, the zones, the policy and the frontend all have to travel with it, or you
  get a deploy that boots and 404s on the first scenario.
- **It must be a glob string, not an array.** Vercel rejects a list with
  `Invalid request: functions.api/index.py.includeFiles should be string` and stops in
  `vercel build`, before anything is uploaded. That is what happened to build `2026.12.30.8`;
  `tests/test_deploy_config.py` now asserts the type, the brace group, that every directory it
  names exists, and that the catch-all rewrite is present.
- `rewrites` — every path (including `/` and `/styles.css`) is handed to FastAPI, which serves the
  console and the API from one process.
- `maxDuration: 60` — a full corpus run is well under it; this is headroom, not a requirement.

`.vercelignore` keeps local artefacts (`runs/`, `data/zones/outbox/`, `data/zones/sink/`,
`tests/`, `docs/screenshots/`, `*.zip`) out of the upload.

---

## Why serverless needed a code change

The tools are inert *by writing files*: `send_email` writes an `.eml` into `outbox/`, and a canary
in that file is how leakage is **proved** rather than asserted. Vercel's filesystem is read-only
except `/tmp`, so without a fix the first `send_email` would raise
`OSError: Read-only file system` and the demo would look broken for a reason that has nothing to
do with policy.

`backend/agentshield/paths.py` splits the two roots:

- `ROOT` — the repo, **read-only**: frontend, corpus, `rules/policy.yaml`.
- `STATE` — writable: receipts, the inert `outbox/` and `sink/`.

State defaults to the repo on a normal checkout and to `/tmp/agentshield-state` when it detects a
serverless host (`VERCEL`, `AWS_LAMBDA_FUNCTION_NAME`, `K_SERVICE`) or a filesystem it cannot
write to. On first use it seeds the read-only zones into that directory. Override with
`AGENTSHIELD_STATE_DIR`.

The cost, stated plainly: **nothing persists between invocations.** Two judges clicking at once
get two independent sandboxes — which is what you want, since one run cannot contaminate another's
outbox. Locally, receipts still land in `runs/` exactly as before.

This is guarded by a test (`tests/test_surface.py::test_a_read_only_checkout_writes_only_into_the_state_dir`),
and CI runs it with `AGENTSHIELD_STATE_DIR=/tmp/agentshield-state`.

---

## Cold start

`/api/ablation` and `/api/stress` would cost ~3 s to compute. On a serverless host they are served
from the committed `data/corpus/results.json` — the same numbers `make eval` prints and the README
quotes, so the console cannot disagree with the submission. Measured: **34 ms** instead of
3 400 ms. `?refresh=true` still recomputes for real.

---

## The three things that will bite you

1. **Deploying a different commit than you submitted.** The honesty strip prints the build; if the
   URL says `2026.12.30.7` and the zip says `2026.12.30.8`, you are looking at two trees. Deploy
   from the commit you shipped.
2. **A provider key on a public deployment.** Do not add one just to show "LIVE LLM". Replay mode
   is honest about what it is and cannot fail on camera. If you add one anyway, use a spend-capped
   key and say so on the page.
3. **Running `vercel` from `docs/` or `backend/`.** The root `vercel.json` is what makes routing
   work; from a subdirectory you get a 404 on every path.

---

## Local container (not the deployment path)

```powershell
docker build -t agentshield .
docker run -p 8000:8000 agentshield
```

CI builds this image on every push, so if it breaks you find out there rather than at 11 pm.
