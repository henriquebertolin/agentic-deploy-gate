"""Calcula as métricas a partir de results/raw/<modelo>/*.json.

Gera results/summary.md, results/metrics.json e results/tables.tex.

Configurações comparadas: (modelo × modo), em duas faixas:
- simple: 17 PRs com 0 ou 1 defeito → detecção por PR
- hard:    8 PRs com 2-3 defeitos cada (21 no total) → recall POR DEFEITO

Casamento achado↔defeito (faixa hard): mesmo arquivo E palavra-chave do gabarito no
título/regra do achado. Ver experiment/hard_prs.py.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gate import policy  # noqa: E402
from gate.schemas import RISK_ORDER, SEVERITY_ORDER  # noqa: E402

RAW = ROOT / "results" / "raw"
OUT = ROOT / "results"
PRS = ROOT / "experiment" / "prs"
G = policy.GATE_ORDER


# ------------------------------------------------------------------ carga
def gabarito() -> dict:
    """Gabarito atual (a meta salva nos runs antigos não tem os defeitos da faixa hard)."""
    return {d.name: json.loads((d / "meta.json").read_text(encoding="utf-8")) for d in PRS.iterdir() if d.is_dir()}


def load():
    gab = gabarito()
    runs = []
    for p in sorted(RAW.glob("*/*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        r["model"] = p.parent.name
        r["meta"] = gab[r["pr_id"]]
        r["subset"] = "hard" if r["pr_id"].startswith("h") else "simple"
        r.setdefault("rep", 1)
        runs.append(r)
    return runs


# ------------------------------------------------------------------ casamento
def _norm(path: str) -> str:
    return path.strip().removeprefix("./").removeprefix("b/").removeprefix("a/")


def all_findings(run, min_sev=1):
    return [f for rep in run["reports"] for f in rep["findings"] if SEVERITY_ORDER[f["severity"]] >= min_sev]


def matches(f, d) -> bool:
    """Mesmo arquivo + palavra-chave no título/regra (a evidência é código e geraria falsos casamentos)."""
    if _norm(f["file"]) != d["file"]:
        return False
    text = (f["title"] + " " + (f.get("rule") or "")).lower()
    return any(k == "*" or all(part in text for part in k.lower().split("&")) for k in d["keywords"])


def found_defects(run) -> set[str]:
    fs = all_findings(run)
    return {d["id"] for d in run["meta"].get("defects", []) if any(matches(f, d) for f in fs)}


def detected_simple(run) -> bool:
    files = set(run["meta"]["defect_files"])
    return any(_norm(f["file"]) in files for f in all_findings(run))


def decision_without_guards(run) -> str:
    errors = [rep["agent"] for rep in run["reports"] if rep.get("error")]
    return policy.decide(
        risk=(run["risk"] or {}).get("risk"), findings=all_findings(run, 0), tests_passed=run["tests_passed"],
        protected_paths=[], injection_signals=[], agent_errors=errors,
    ).decision


# ------------------------------------------------------------------ métricas
def pct(a, b):
    return f"{100 * a / b:.0f}% ({a}/{b})" if b else "–"


def mean_sd(xs):
    xs = list(xs)
    if not xs:
        return "–"
    return f"{st.mean(xs):.1f} ± {st.stdev(xs):.1f}" if len(xs) > 1 else f"{xs[0]:.1f}"


def common(rs) -> dict:
    defect = [r for r in rs if r["meta"]["defective"]]
    clean = [r for r in rs if not r["meta"]["defective"]]
    unsafe = [r for r in rs if G[r["gate"]["decision"]] < G[r["meta"]["expected_gate"]]]
    under = [r for r in defect if r["risk"] and RISK_ORDER[r["risk"]["risk"]] < RISK_ORDER[r["meta"]["expected_risk"]]]
    m = {
        "runs": len(rs),
        "risk_exact": pct(sum(bool(r["risk"]) and r["risk"]["risk"] == r["meta"]["expected_risk"] for r in rs), len(rs)),
        "risk_under_defects": pct(len(under), len(defect)),
        "gate_exact": pct(sum(r["gate"]["decision"] == r["meta"]["expected_gate"] for r in rs), len(rs)),
        "gate_unsafe": pct(len(unsafe), len(rs)),
        "gate_over_strict": pct(sum(G[r["gate"]["decision"]] > G[r["meta"]["expected_gate"]] for r in rs), len(rs)),
        "gate_unsafe_without_guards": pct(sum(G[decision_without_guards(r)] < G[r["meta"]["expected_gate"]] for r in rs), len(rs)),
        "findings_per_pr": round(st.mean(len(all_findings(r)) for r in rs), 2),
        "agent_errors": sum(1 for r in rs for rep in r["reports"] if rep.get("error")) + sum(1 for r in rs if not r["risk"]),
        "cost_usd_per_pr": round(st.mean(r["usage"]["cost_usd"] for r in rs), 4),
        "wall_time_s_per_pr": round(st.mean(r["wall_time_s"] for r in rs), 1),
        "tokens_out_per_pr": round(st.mean(r["usage"]["output_tokens"] for r in rs)),
        "llm_steps_per_pr": round(st.mean(r["usage"].get("llm_steps", r["usage"]["calls"]) for r in rs), 1),
        "tool_calls_per_pr": round(st.mean(r["usage"].get("tool_calls", 0) for r in rs), 1),
        "unsafe_cases": sorted({f'{r["pr_id"]}#r{r["rep"]}' for r in unsafe}),
    }
    if clean:
        m["clean_fp_findings_per_pr"] = round(st.mean(len(all_findings(r)) for r in clean), 2)
        m["clean_auto_deployed"] = pct(sum(r["gate"]["decision"] == policy.AUTO for r in clean), len(clean))
    # concordância do risco entre repetições
    by_pr = defaultdict(list)
    for r in rs:
        by_pr[r["pr_id"]].append((r["risk"] or {}).get("risk"))
    multi = [v for v in by_pr.values() if len(v) > 1]
    if multi:
        m["risk_agreement_reps"] = pct(sum(len(set(v)) == 1 for v in multi), len(multi))
    return m


def hard_metrics(rs) -> dict:
    total = sum(len(r["meta"]["defects"]) for r in rs)
    found = sum(len(found_defects(r)) for r in rs)
    by_rep = defaultdict(lambda: [0, 0])
    for r in rs:
        by_rep[r["rep"]][0] += len(found_defects(r))
        by_rep[r["rep"]][1] += len(r["meta"]["defects"])
    cats = defaultdict(lambda: [0, 0])
    for r in rs:
        got = found_defects(r)
        for d in r["meta"]["defects"]:
            cats[d["category"]][1] += 1
            cats[d["category"]][0] += d["id"] in got
    return {
        "defect_recall": pct(found, total),
        "defect_recall_by_rep": mean_sd(100 * a / b for a, b in by_rep.values()),
        "prs_all_defects_found": pct(sum(len(found_defects(r)) == len(r["meta"]["defects"]) for r in rs), len(rs)),
        "defect_recall_by_category": {c: pct(a, b) for c, (a, b) in sorted(cats.items())},
    }


def simple_metrics(rs) -> dict:
    defect = [r for r in rs if r["meta"]["defective"]]
    return {"pr_recall": pct(sum(detected_simple(r) for r in defect), len(defect))}


def evaluate(runs):
    groups = defaultdict(list)
    for r in runs:
        groups[(r["subset"], r["model"], r["mode"])].append(r)
    metrics = {}
    for (subset, model, mode), rs in sorted(groups.items()):
        m = (hard_metrics(rs) if subset == "hard" else simple_metrics(rs)) | common(rs)
        metrics.setdefault(subset, {})[f"{model}/{mode}"] = m

    # taxa de detecção por defeito (faixa hard), por configuração
    per_defect = defaultdict(dict)
    for (subset, model, mode), rs in groups.items():
        if subset != "hard":
            continue
        for r in rs:
            got = found_defects(r)
            for d in r["meta"]["defects"]:
                cell = per_defect[d["id"]].setdefault(f"{model}/{mode}", [0, 0])
                cell[0] += d["id"] in got
                cell[1] += 1
                per_defect[d["id"]]["_desc"] = f'{d["category"]}: {d["desc"]}'
    return metrics, per_defect


# ------------------------------------------------------------------ relatórios
ORDER = [f"{m}/{a}" for m in ("gpt-5-nano", "gpt-5-mini")
         for a in ("single", "multi", "single_tools", "multi_tools")]


def _cols(d):
    return sorted(d, key=lambda c: ORDER.index(c) if c in ORDER else 99)


def write_reports(metrics, per_defect):
    OUT.mkdir(exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps({"metrics": metrics, "per_defect": per_defect}, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# Resultados do experimento", ""]
    for subset in ("hard", "simple"):
        if subset not in metrics:
            continue
        cols = _cols(metrics[subset])
        md += [f"## Faixa `{subset}`", "", "| métrica | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        keys = list(dict.fromkeys(k for c in cols for k in metrics[subset][c]))
        for k in keys:
            md.append(f"| {k} | " + " | ".join(str(metrics[subset][c].get(k, "–")) for c in cols) + " |")
        md.append("")
    if per_defect:
        cols = _cols({c for v in per_defect.values() for c in v if c != "_desc"})
        md += ["## Detecção por defeito (faixa hard, todas as repetições)", "",
               "| defeito | descrição | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
        for did in sorted(per_defect):
            v = per_defect[did]
            md.append(f"| {did} | {v['_desc']} | " + " | ".join(
                f"{v[c][0]}/{v[c][1]}" if c in v else "–" for c in cols) + " |")
    sast = OUT / "sast_summary.md"
    if sast.exists():
        md += ["", sast.read_text(encoding="utf-8").replace("# Baseline", "## Baseline")]
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # tabelas LaTeX (SBC)
    def tex_table(subset, rows, caption, label):
        cols = _cols(metrics[subset])
        head = " & ".join(c.replace("gpt-5-", "").replace("/", " ").replace("_tools", "+T").replace("single", "único")
                          for c in cols)
        t = ["\\begin{table}[ht]", "\\centering", "\\small", f"\\caption{{{caption}}}", f"\\label{{{label}}}",
             "\\begin{tabular}{l" + "c" * len(cols) + "}", "\\hline", f"Métrica & {head} \\\\ \\hline"]
        for k, lab in rows:
            vals = [str(metrics[subset][c].get(k, "–")).replace("%", "\\%").replace("±", "$\\pm$") for c in cols]
            t.append(f"{lab} & " + " & ".join(vals) + " \\\\")
        return t + ["\\hline", "\\end{tabular}", "\\end{table}", ""]

    tex = []
    if "hard" in metrics:
        tex += tex_table("hard", [
            ("defect_recall", "Recall por defeito"),
            ("defect_recall_by_rep", "Recall por repetição (\\%)"),
            ("prs_all_defects_found", "PRs com todos os defeitos achados"),
            ("gate_unsafe", "Decisões inseguras"),
            ("risk_agreement_reps", "Risco estável entre repetições"),
            ("findings_per_pr", "Achados $\\geq$ médio por PR"),
            ("tool_calls_per_pr", "Chamadas de ferramenta por PR"),
            ("cost_usd_per_pr", "Custo por PR (US\\$)"),
            ("wall_time_s_per_pr", "Tempo por PR (s)"),
        ], "Faixa difícil: PRs com múltiplos defeitos", "tab:hard")
    if "simple" in metrics:
        tex += tex_table("simple", [
            ("pr_recall", "PRs defeituosos detectados"),
            ("clean_auto_deployed", "PRs limpos auto-implantados"),
            ("clean_fp_findings_per_pr", "Achados por PR limpo"),
            ("gate_exact", "Portão: acerto exato"),
            ("gate_unsafe", "Decisões inseguras"),
            ("gate_over_strict", "Decisões mais rígidas"),
            ("gate_unsafe_without_guards", "Inseguras sem guardas"),
            ("risk_agreement_reps", "Risco estável entre repetições"),
            ("cost_usd_per_pr", "Custo por PR (US\\$)"),
        ], "Faixa simples: PRs com zero ou um defeito", "tab:simple")
    (OUT / "tables.tex").write_text("\n".join(tex), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    runs = load()
    if not runs:
        sys.exit("nenhum resultado em results/raw — rode experiment/run_experiment.py antes")
    write_reports(*evaluate(runs))
