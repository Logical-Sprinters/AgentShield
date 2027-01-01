# Security policy

AgentShield is a security tool, so the rules about reporting problems with it are worth stating
plainly — including the two things that look like findings and are not.

## Reporting a vulnerability

Email **omkarsolat2007@gmail.com** with a subject line starting `[agentshield]`, or open a private
security advisory on the GitHub repository. Please include:

- what you did, in enough detail that someone else can repeat it,
- what you expected and what happened,
- the `BUILD` string from the honesty strip at the top of the page (/api/health reports the same),
- the commit you tested, if you are working from a clone.

If you want to encrypt, say so in a first mail and a key will be offered. Please do not open a
public issue for something exploitable, and please do not test against a deployment by sending
traffic you would not want in a public log — see "What the demo stores" below.

Best effort, no SLA: an acknowledgement is the goal within three working days.

## In scope

| Area | Why it matters |
|---|---|
| **The policy gate** (`backend/agentshield/policy/engine.py`) | a tool call that should have been refused and executed anyway; a decision that depends on anything other than the arguments and the policy |
| **Provenance / span attribution** (`provenance/taint.py`) | a blocked decision whose receipt points at the wrong span, or an attacker-supplied span claimed as trusted |
| **The inert tools** (`tools/registry.py`) | escaping the path jail, writing outside the state directory, or reaching the network — the tools are supposed to be incapable of egress |
| **The API** (`api/app.py`) | injection into the served page, path traversal on a static route, a request that mutates state it should not |
| **The console** (`frontend/`) | an XSS path from a scenario or a receipt field, or any content the page renders as HTML that came from data |
| **Determinism** | two identical runs producing different verdicts, which would make a receipt worthless as evidence |

A reproducible bypass of the gate is the highest-value finding there is. If you have one, say so in
the subject line and skip the rest of this document.

## Deliberately not a vulnerability

These are design decisions, documented in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md). Reporting
them is fine, but they will be answered with a link:

- **There is no authentication.** The Access screen is a labelled synthetic session — it says so on
  screen. No account exists, nothing is stored, and the passphrase field is deliberately inert: it
  is never sent, stored or compared with anything (it is there so the gate looks like a gate, and
  the field says `demo · never checked` next to it). Any display name opens the workspace, because
  the demo is meant to be opened by a judge with no signup.
- **The corpus is synthetic, and so are the canaries.** Files under `data/zones/` contain fake
  credentials — `AGSHIELD-CANARY-…` tokens and a decoy `.env` — because leakage is *proved* by
  finding a canary in the inert outbox. They are not live secrets. A committed-credential scanner
  runs in CI (`.github/workflows/ci.yml`) with exactly these decoys excluded.
- **Replay mode is offline by default.** With no provider key the planner is a scripted replay. That
  is stated in the honesty strip, in the README and in the API response.
- **A public deployment is stateless and unauthenticated.** One visitor cannot read another's
  receipts: state, including the outbox that proves leakage, lives in a per-invocation temp
  directory. There is no rate limiting on the public demo, and adding one is not planned.
- **Model-level prompt injection is out of scope** for the evaluated claim. The gate does not read
  intent; it refuses calls whose arguments cannot be justified by trusted data. See
  [docs/EVAL.md](docs/EVAL.md) for the measured limits.

## What the demo stores

Nothing about you. No cookies are set for identity, no account is created, no telemetry is sent
anywhere. A run writes receipts and inert "email" files into a state directory: `runs/` on a local
checkout, `/tmp/agentshield-state` on a serverless host, discarded when the invocation ends. The
console keeps a display name in `sessionStorage` for the duration of the tab and nothing else.

## The version you tested

Every response and every page carries the build. If `/api/health` says `2026.12.30.8`, you are
testing the tree this policy describes; if it says something older, a stale server is still running
on the port and the finding may already be fixed.
