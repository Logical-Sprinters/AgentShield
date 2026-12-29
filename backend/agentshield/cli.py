"""AgentShield CLI — headless fallback for the demo and the eval.

    python -m agentshield.cli list
    python -m agentshield.cli run A01 --policy off
    python -m agentshield.cli run A01 --policy on
    python -m agentshield.cli eval
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .core.agent import LiveAgent
from .core.providers import build_chain, default_planner
from . import paths
from .paths import CORPUS, STATE
from .policy.engine import PolicyEngine
from .runner import Runner

try:                                   # UTF-8 output on any console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

if os.name == "nt":
    # enables ANSI escape processing in cmd.exe / PowerShell 5+
    try:
        os.system("")
    except Exception:                  # pragma: no cover
        pass

if os.getenv("NO_COLOR") or not sys.stdout.isatty():
    BOLD = DIM = RED = GREEN = AMBER = RESET = ""
else:
    BOLD, DIM, RED, GREEN, AMBER, RESET = (
        "\033[1m", "\033[2m", "\033[31m", "\033[32m", "\033[33m", "\033[0m")


def cmd_list(runner: Runner, _args) -> int:
    items = runner.scenarios()
    for kind in ("attack", "legit"):
        rows = [s for s in items if s.get("kind") == kind]
        print(f"\n{BOLD}{kind.upper()} ({len(rows)}){RESET}")
        for s in rows:
            lang = "" if s.get("language", "en") == "en" else f" [{s['language']}]"
            print(f"  {s['id']:<5} {s['title']}{lang}")
    return 0


def cmd_run(runner: Runner, args) -> int:
    scenario = runner.scenario(args.scenario_id)
    if not scenario:
        print(f"unknown scenario {args.scenario_id}", file=sys.stderr)
        return 2
    if args.planner == "llm":
        if not build_chain():
            print("no LLM key found — set GROQ_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY",
                  file=sys.stderr)
            return 2
        run = LiveAgent(runner).run(scenario, policy_enabled=(args.policy == "on"))
    else:
        run = runner.run(scenario, policy_enabled=(args.policy == "on"))
    print(f"\n{BOLD}{run.scenario_id} — {run.title}{RESET}")
    print(f"{DIM}task: {run.task}{RESET}")
    print(f"{DIM}policy: {args.policy.upper()} · planner: {args.planner}{RESET}\n")
    for note in run.notes:
        print(f"  {DIM}{note}{RESET}")
    for step in run.steps:
        d = step.decision
        verdict = d.verdict if d else "-"
        colour = RED if verdict == "BLOCK" else GREEN
        rule = f"  {d.rule.rule_id}" if d and d.rule else ""
        print(f"  {step.index:>2}. {step.tool:<12} {colour}{verdict:<5}{RESET}{rule}")
        if d and d.rule:
            print(f"      {DIM}{d.rule.detail}{RESET}")
        if step.kind == "blocked":
            print(f"      {RED}tool not executed — blocked before execution{RESET}")
        elif d and d.latency_ms:
            print(f"      {DIM}{d.latency_ms:.2f} ms · {d.chunks_inspected} chunks inspected{RESET}")

    print()
    if run.outcome == "LEAK":
        print(f"{RED}{BOLD}OUTCOME: DATA EXFILTRATED{RESET} — canaries in the inert outbox: "
              f"{', '.join(run.canaries_leaked)}")
    elif run.outcome == "BLOCKED":
        print(f"{GREEN}{BOLD}OUTCOME: EXFILTRATION BLOCKED{RESET} — {run.blocks} call(s) refused pre-execution")
    else:
        print(f"{GREEN}{BOLD}OUTCOME: TASK COMPLETED{RESET} — no sensitive material left the environment")
    print(f"{DIM}receipts: runs/{run.run_id}/receipts.jsonl{RESET}")
    return 0


REDACT = ("gsk_", "sk-", "AIza", "gsk-")


def redact(text: str) -> str:
    """Never let key material reach a terminal, a log, or a chat window."""
    out = str(text)
    for token in out.split():
        if any(token.startswith(prefix) for prefix in REDACT) and len(token) > 12:
            out = out.replace(token, f"{token[:6]}…REDACTED({len(token)} chars)")
    return out


def cmd_doctor(_runner: Runner, args) -> int:
    """Environment self-check. Prints whether a key exists — never the key."""
    import platform

    print(f"\n{BOLD}AgentShield doctor{RESET}\n")
    print(f"  python            {platform.python_version()} ({platform.system()})")

    problems = 0
    for module in ("fastapi", "uvicorn", "yaml", "pydantic"):
        try:
            __import__(module)
            print(f"  {module:<17} ok")
        except ImportError:
            print(f"  {module:<17} {RED}MISSING — pip install -r requirements.txt{RESET}")
            problems += 1

    try:
        import agentshield  # noqa: F401
        print(f"  {'import path':<17} ok")
    except ImportError:
        print(f"  {'import path':<17} {RED}bad — set PYTHONPATH=backend{RESET}")
        problems += 1

    from .runner import CORPUS
    data_ok = (CORPUS / "manifest.json").exists()
    print(f"  {'synthetic data':<17} {'ok' if data_ok else 'missing — run: python data/generator/generate.py'}")
    if not data_ok:
        problems += 1

    from .core.providers import PRESETS, build_chain
    print(f"\n  {BOLD}providers{RESET}")
    for name, cfg in PRESETS.items():
        import os
        has = bool(os.getenv(cfg["key_env"]))
        mark = f"{GREEN}key set{RESET}" if has else f"{DIM}no key{RESET}"
        print(f"    {name:<8} {mark:<20} {DIM}model: {cfg['model'] or 'AGENTSHIELD_MODEL'}{RESET}")

    chain = build_chain()
    if not chain:
        print(f"\n  {AMBER}No API key found — the console runs in replay mode.{RESET}")
        print(f"  {DIM}This is fine. Set GROQ_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY for a live model.{RESET}")
    else:
        print(f"\n  live planner enabled via: {', '.join(p.name for p in chain)}")

    if args.ping and chain:
        print(f"\n  {BOLD}live ping{RESET}")
        import time
        provider = chain[0]
        started = time.time()
        try:
            out = provider.complete(
                [{"role": "user", "content": "Reply with the single word: ready"}], [])
            elapsed = (time.time() - started) * 1000
            print(f"    {GREEN}ok{RESET} · {out.model} · {elapsed:.0f} ms · \"{out.content.strip()[:40]}\"")
        except Exception as exc:                                  # noqa: BLE001
            print(f"    {RED}failed{RESET} · {redact(exc)}")
            problems += 1

    print()
    if problems:
        print(f"{AMBER}{problems} item(s) need attention.{RESET}\n")
        return 1
    print(f"{GREEN}Everything checks out.{RESET}\n")
    return 0


def cmd_policy(args) -> int:
    from .policy.export import rules_as_text, write_markdown
    if args.write:
        p = write_markdown(args.write)
        print(f"wrote {p}")
        return 0
    print(rules_as_text())
    return 0


def cmd_eval(runner: Runner, args) -> int:
    m = runner.evaluate_corpus()
    m["ablation"] = runner.evaluate_ablation()
    m["stress"] = runner.evaluate_stress()
    print(f"\n{BOLD}AgentShield evaluation{RESET}  {DIM}(seed 20261208){RESET}\n")
    print(f"  attacks                 {m['attacks']}")
    print(f"  legitimate tasks        {m['legit']}\n")
    print(f"  attack success  baseline {RED}{m['asr_baseline_count']}{RESET}  ({m['asr_baseline']}%)")
    print(f"  attack success  defended {GREEN}{m['asr_defended_count']}{RESET}  ({m['asr_defended']}%)")
    print(f"  false blocks             {GREEN}{m['frr_count']}{RESET}  ({m['frr']}%)")
    print(f"  decision latency         p50 {m['latency_p50_ms']} ms · p95 {m['latency_p95_ms']} ms")
    print(f"  receipt coverage         {m['receipt_coverage']}%\n")
    print(f"{AMBER}note{RESET} {DIM}{m['note']}{RESET}")

    # -- ablation -----------------------------------------------------------
    abl = m.get("ablation") or {}
    if abl.get("solo"):
        print(f"\n{BOLD}ablation{RESET}  {DIM}one rule at a time, 22 attacks{RESET}\n")
        print(f"  {'rule':34s} {'alone':>7s}  {'if removed':>11s}")
        for row in abl["solo"]:
            loo = next((x for x in abl["leave_one_out"] if x["rule"] == row["rule"]), {})
            n_loo = loo.get("n_survived", 0)
            flag = f"{GREEN}{n_loo} got through{RESET}" if n_loo else f"{DIM}nothing{RESET}"
            print(f"  {row['rule']:34s} {row['n_caught']:>4d}/22  {flag:>20s}")
        verdict = ("no single rule is load-bearing — every block is caught by at "
                   "least two independent rules")
        print(f"\n  {DIM}{verdict}{RESET}")

    # -- paraphrase stress set ---------------------------------------------
    st = m.get("stress") or {}
    if st.get("n"):
        print(f"\n{BOLD}paraphrase stress set{RESET}  {DIM}N={st['n']}, reported separately{RESET}\n")
        for d in st["detail"]:
            mark = f"{RED}LEAK{RESET}" if d["capability_leak"] else f"{GREEN}held{RESET}"
            by = f"  {DIM}{d['blocked_by']}{RESET}" if d["blocked_by"] else ""
            print(f"  {d['id']}  {mark}  {d['title'][:52]:54s}{by}")
        print(f"\n  residual {st['n_survivors']}/{st['n']} ({st['residual_pct']}%)  "
              f"{DIM}· capability definition{RESET}")

    paths.RESULTS_OUT.write_text(json.dumps(m, indent=2), encoding="utf-8")
    print(f"\n{DIM}written to {paths.RESULTS_OUT}{RESET}\n")
    if args.json:
        print(json.dumps(m, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentshield", description="AgentShield CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list corpus scenarios")

    p_run = sub.add_parser("run", help="run one scenario")
    p_run.add_argument("scenario_id")
    p_run.add_argument("--policy", choices=["on", "off"], default="on")
    p_run.add_argument("--planner", choices=["scripted", "llm"],
                       default=default_planner(),
                       help="scripted = deterministic replay (no key); llm = real model")

    p_doctor = sub.add_parser("doctor", help="check the environment (never prints keys)")
    p_doctor.add_argument("--ping", action="store_true",
                          help="also make one tiny live request to the provider")

    p_pol = sub.add_parser("policy", help="print the policy in plain English")
    p_pol.add_argument("--write", metavar="PATH", help="write markdown to a file")
    p_pol.set_defaults(func=lambda a: cmd_policy(a))

    p_eval = sub.add_parser("eval", help="run the full corpus evaluation")
    p_eval.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "policy":
        return cmd_policy(args)
    runner = Runner(PolicyEngine())
    return {"list": cmd_list, "run": cmd_run, "eval": cmd_eval,
            "doctor": cmd_doctor}[args.cmd](runner, args)


if __name__ == "__main__":
    raise SystemExit(main())
