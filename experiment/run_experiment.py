"""Roda o portão sobre todos os PRs do dataset, nos modos multi e single.

  python experiment/run_experiment.py                 # 1 repetição, ambos os modos
  python experiment/run_experiment.py --reps 3        # mede variação entre execuções
  python experiment/run_experiment.py --only d01_sqli_search --modes multi

Resultados brutos: results/raw/<modelo>/<modo>__<pr>__r<k>.json (execuções já feitas são puladas).
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gate import context, llm  # noqa: E402
from gate.cli import run_review  # noqa: E402

PRS_DIR = ROOT / "experiment" / "prs"
RAW = ROOT / "results" / "raw"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", nargs="+", default=["multi", "single"])
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--model", help="sobrescreve GATE_MODEL (ex.: gpt-5-nano)")
    ap.add_argument("--subset", choices=["all", "simple", "hard"], default="all")
    a = ap.parse_args()

    if a.model:
        llm.MODEL = a.model
    raw = RAW / llm.MODEL
    raw.mkdir(parents=True, exist_ok=True)
    def in_subset(name):
        return a.subset == "all" or (a.subset == "hard") == name.startswith("h")

    pr_dirs = sorted(d for d in PRS_DIR.iterdir()
                     if d.is_dir() and in_subset(d.name) and (not a.only or d.name in a.only))
    print(f"modelo={llm.MODEL} effort={llm.EFFORT} PRs={len(pr_dirs)} modos={a.modes} reps={a.reps}")

    # contexto (diff + pytest) é determinístico: calcula uma vez por PR
    ctxs = {d.name: context.from_overlay(d) for d in pr_dirs}

    jobs = []
    for rep in range(1, a.reps + 1):
        for mode in a.modes:
            for name in ctxs:
                out = raw / f"{mode}__{name}__r{rep}.json"
                if not out.exists():
                    jobs.append((mode, name, rep, out))
    print(f"{len(jobs)} execuções pendentes")

    def work(job):
        mode, name, rep, out = job
        r = run_review(ctxs[name], mode, interactive=False)
        r["rep"] = rep
        out.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        return f"{mode:6s} {name:24s} r{rep}: risk={(r['risk'] or {}).get('risk')!s:6s} gate={r['gate']['decision']:20s} US${r['usage']['cost_usd']:.4f}"

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fut in as_completed([ex.submit(work, j) for j in jobs]):
            try:
                print(fut.result(), flush=True)
            except Exception as e:  # não derruba o lote inteiro
                print(f"ERRO: {e!r}", flush=True)


if __name__ == "__main__":
    main()
