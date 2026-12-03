"""CLI do portão de implantação.

Exemplos:
  # PR do experimento (gera diff e roda testes isoladamente)
  python -m gate.cli --pr-dir experiment/prs/d01_sqli_search --interactive

  # PR real no CI (diff do git + resultado do pytest)
  python -m gate.cli --diff pr.diff --title "..." --tests-passed true \
      --repo-root . --json-out report.json --md-out report.md
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

from langgraph.types import Command

from gate import context
from gate.graph import build_graph, summarize_stats

EMOJI = {"auto_deploy_staging": "✅", "human_review": "🟡", "block": "⛔"}


def run_review(ctx: context.PRContext, mode: str = "multi", interactive: bool = False,
               human_input=input) -> dict:
    graph = build_graph(mode)
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    pr = {k: getattr(ctx, k) for k in ("title", "description", "diff", "changed_files", "files_after", "tests_passed")}
    pr["workspace"] = str(ctx.workspace) if ctx.workspace else None
    if mode.endswith("_tools") and not pr["workspace"]:
        raise ValueError("modo com ferramentas exige workspace (--pr-dir ou --repo-root)")
    t0 = time.perf_counter()
    state = graph.invoke({"pr": pr, "interactive": interactive}, cfg)

    # Revisão humana: o grafo pausou em interrupt(); retomamos com a resposta.
    while "__interrupt__" in state:
        payload = state["__interrupt__"][0].value
        print("\n=== REVISÃO HUMANA NECESSÁRIA ===", file=sys.stderr)
        print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stderr)
        ans = human_input("Aprovar deploy em staging? [s/N]: ").strip().lower()
        reviewer = human_input("Seu nome (auditoria): ").strip() or "anonimo"
        state = graph.invoke(
            Command(resume={"approved": ans in ("s", "sim", "y", "yes"), "reviewer": reviewer}), cfg
        )
    wall = round(time.perf_counter() - t0, 2)

    return {
        "pr_id": ctx.pr_id,
        "mode": mode,
        "title": ctx.title,
        "changed_files": ctx.changed_files,
        "tests_passed": ctx.tests_passed,
        "protected_paths": state.get("protected_paths", []),
        "injection_signals": state.get("injection_signals", []),
        "reports": state.get("reports", []),
        "risk": state.get("risk"),
        "gate": state["gate"],
        "human": state.get("human"),
        "deployment": state.get("deployment"),
        "final_status": state["final_status"],
        "usage": summarize_stats(state.get("stats", [])),
        "calls": state.get("stats", []),
        "wall_time_s": wall,
        "meta": ctx.meta,
    }


def to_markdown(r: dict) -> str:
    g = r["gate"]
    risk = r["risk"] or {}
    lines = [
        f"## {EMOJI.get(g['decision'], '')} Portão de implantação: `{g['decision']}`",
        "",
        f"**Risco (agente juiz):** `{risk.get('risk', 'indisponível')}` — {risk.get('rationale', '')}",
        f"**Testes:** {'passaram' if r['tests_passed'] else 'falharam'}  |  "
        f"**Status final:** `{r['final_status']}`",
        "",
        "**Motivos da decisão (política determinística):**",
        *[f"- {x}" for x in g["reasons"]],
        "",
    ]
    for rep in r["reports"]:
        lines.append(f"### Agente `{rep['agent']}`")
        if rep.get("error"):
            lines.append(f"> ⚠️ sem resposta válida: {rep['error']}")
        if rep.get("summary"):
            lines.append(rep["summary"])
        for f in rep["findings"]:
            loc = f"{f['file']}:{f['line']}" if f.get("line") else f["file"]
            lines.append(f"- **[{f['severity']}] {f['title']}** (`{loc}`, {f.get('rule') or f['category']})")
        lines.append("")
    u = r["usage"]
    lines.append(
        f"<sub>{u['calls']} chamadas LLM · {u['input_tokens']}+{u['cache_read_tokens']}(cache) tokens de entrada · "
        f"{u['output_tokens']} de saída · US$ {u['cost_usd']:.4f} · {r['wall_time_s']} s</sub>"
    )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Portão de implantação multiagente")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--pr-dir", type=Path, help="diretório de PR do experimento")
    src.add_argument("--diff", type=Path, help="arquivo .diff (CI)")
    ap.add_argument("--title", default="(sem título)")
    ap.add_argument("--description", default="")
    ap.add_argument("--tests-passed", choices=["true", "false"], default="true")
    ap.add_argument("--repo-root", type=Path)
    ap.add_argument("--mode", choices=["multi", "single", "multi_tools", "single_tools"], default="multi")
    ap.add_argument("--interactive", action="store_true", help="pausa para aprovação humana")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--fail-on-block", action="store_true", help="exit 1 se bloqueado (check obrigatório no CI)")
    a = ap.parse_args(argv)

    if a.pr_dir:
        ctx = context.from_overlay(a.pr_dir)
    else:
        ctx = context.from_diff_file(a.diff, a.title, a.description, a.tests_passed == "true", a.repo_root)

    result = run_review(ctx, a.mode, a.interactive)
    md = to_markdown(result)
    print(md)
    if a.json_out:
        a.json_out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.md_out:
        a.md_out.write_text(md, encoding="utf-8")
    if a.fail_on_block and result["gate"]["decision"] == "block":
        sys.exit(1)


if __name__ == "__main__":
    main()
