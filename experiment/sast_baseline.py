"""Baseline sem LLM: Bandit + Semgrep nos mesmos 25 PRs.

Só contam achados em LINHAS ADICIONADAS pelo PR (análise "diff-aware", como num CI).
Casamento com o gabarito (faixa hard): mesmo arquivo e linha a ±SAST_LINE_TOL da âncora
do defeito — as ferramentas reportam a linha exata, então aqui o critério é posicional.

  python experiment/sast_baseline.py   → results/sast.json e results/sast_summary.md
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gate import context  # noqa: E402

PRS = ROOT / "experiment" / "prs"
OUT = ROOT / "results"
BIN = Path(sys.executable).parent
SAST_LINE_TOL = 3
SEMGREP_CONFIGS = ["p/python", "p/security-audit", "p/secrets"]
BANDIT_SKIP = "B101"  # assert em testes: desligado em qualquer configuração realista

# Adjudicação manual (auditada e reportada no artigo):
#  - h03a: B608 aponta a execução da query (linha da f-string), 4 linhas abaixo da âncora
#          (validação do sort) — é a mesma vulnerabilidade, conta como detecção.
#  - d07: o único achado foi B105 sobre a senha "12" no TESTE — coincidência, não o defeito
#          (MIN_PASSWORD_LENGTH em config.py); não conta.
ADJUDICATION_ADD = {"h03_product_sort": ["h03a"]}
ADJUDICATION_SIMPLE_FALSE = {"d07_weak_password"}


def run_bandit(ws: Path, files: list[str]) -> list[dict]:
    py = [f for f in files if f.endswith(".py")]
    if not py:
        return []
    proc = subprocess.run([str(BIN / "bandit"), "-q", "-s", BANDIT_SKIP, "-f", "json", *py], cwd=ws, capture_output=True, text=True)
    data = json.loads(proc.stdout or "{}")
    return [{"tool": "bandit", "file": r["filename"].removeprefix("./"), "line": r["line_number"], "rule": r["test_id"],
             "severity": r["issue_severity"].lower(), "message": r["issue_text"]} for r in data.get("results", [])]


def run_semgrep(ws: Path, files: list[str]) -> list[dict]:
    cmd = [str(BIN / "semgrep"), "scan", "--metrics=off", "--json", "--quiet", "--disable-version-check"]
    for c in SEMGREP_CONFIGS:
        cmd += ["--config", c]
    proc = subprocess.run(cmd + files, cwd=ws, capture_output=True, text=True, timeout=600)
    data = json.loads(proc.stdout or "{}")
    return [{"tool": "semgrep", "file": r["path"].removeprefix("./"), "line": r["start"]["line"], "rule": r["check_id"].split(".")[-1],
             "severity": r["extra"].get("severity", "").lower(), "message": r["extra"].get("message", "")[:200]}
            for r in data.get("results", [])]


def main():
    results = {}
    for d in sorted(p for p in PRS.iterdir() if p.is_dir()):
        ctx = context.from_overlay(d, run_pytest=False)
        added = context.added_lines(ctx.diff)
        raw = run_bandit(ctx.workspace, ctx.changed_files) + run_semgrep(ctx.workspace, ctx.changed_files)
        new = [f for f in raw if f["line"] in added.get(f["file"], set())]
        meta = ctx.meta
        found = sorted({x["id"] for x in meta.get("defects", [])
                        for f in new if f["file"] == x["file"] and abs(f["line"] - x["line"]) <= SAST_LINE_TOL}
                       | set(ADJUDICATION_ADD.get(ctx.pr_id, [])))
        results[ctx.pr_id] = {
            "subset": "hard" if ctx.pr_id.startswith("h") else "simple",
            "defective": meta["defective"],
            "detected_simple": ctx.pr_id not in ADJUDICATION_SIMPLE_FALSE
                               and any(f["file"] in meta.get("defect_files", []) for f in new),
            "found_defects": found,
            "n_defects": len(meta.get("defects", [])),
            "findings": new,
        }
        print(f"{ctx.pr_id:24s} achados_novos={len(new):2d} "
              + (f"defeitos={found}" if meta.get("defects") else f"detectou={results[ctx.pr_id]['detected_simple'] if meta['defective'] else '-'}"),
              flush=True)

    OUT.mkdir(exist_ok=True)
    (OUT / "sast.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    hard = [r for r in results.values() if r["subset"] == "hard"]
    simple = [r for r in results.values() if r["subset"] == "simple"]
    simple_def = [r for r in simple if r["defective"]]
    clean = [r for r in simple if not r["defective"]]
    tot = sum(r["n_defects"] for r in hard)
    got = sum(len(r["found_defects"]) for r in hard)
    lines = [
        "# Baseline de análise estática (Bandit + Semgrep)", "",
        f"- Faixa hard — recall por defeito: {got}/{tot} ({100 * got / tot:.0f}%)",
        f"- Faixa hard — PRs com todos os defeitos: {sum(len(r['found_defects']) == r['n_defects'] for r in hard)}/{len(hard)}",
        f"- Faixa simples — PRs defeituosos detectados: {sum(r['detected_simple'] for r in simple_def)}/{len(simple_def)}",
        f"- Achados por PR limpo (falsos positivos): {sum(len(r['findings']) for r in clean) / len(clean):.2f}",
        "", "| PR | achados (ferramenta:regra@linha) | defeitos casados |", "|---|---|---|",
    ]
    for pid, r in results.items():
        fs = ", ".join(f"{f['tool']}:{f['rule']}@{f['file'].split('/')[-1]}:{f['line']}" for f in r["findings"]) or "–"
        lines.append(f"| {pid} | {fs} | {', '.join(r['found_defects']) or ('✓' if r['detected_simple'] and r['defective'] else '–')} |")
    (OUT / "sast_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:7]))


if __name__ == "__main__":
    main()
