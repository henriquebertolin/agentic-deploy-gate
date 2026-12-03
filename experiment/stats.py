"""Testes estatísticos da faixa hard (recall por defeito) → results/stats.md

Comparações pareadas por (PR, repetição, defeito):
  - McNemar exato (binomial sobre os pares discordantes)
  - IC 95% da diferença de recall por bootstrap reamostrando PRs (cluster bootstrap)
Controle de computação: união dos achados das 3 repetições de uma configuração.
Decisões inseguras: teste exato de Fisher.
"""
from __future__ import annotations

import random
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import binomtest, fisher_exact

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiment")]

from evaluate import found_defects, load  # noqa: E402
from gate import policy  # noqa: E402

G = policy.GATE_ORDER


def collect():
    runs = [r for r in load() if r["subset"] == "hard"]
    found, unsafe, n = defaultdict(dict), defaultdict(int), defaultdict(int)
    meta = {}
    for r in runs:
        cfg = f'{r["model"]}/{r["mode"]}'
        found[cfg][(r["pr_id"], r["rep"])] = found_defects(r)
        meta[r["pr_id"]] = [d["id"] for d in r["meta"]["defects"]]
        unsafe[cfg] += G[r["gate"]["decision"]] < G[r["meta"]["expected_gate"]]
        n[cfg] += 1
    return found, unsafe, n, meta


def mcnemar(a, b, meta):
    only_a = only_b = 0
    for key in a.keys() & b.keys():
        for d in meta[key[0]]:
            x, y = d in a[key], d in b[key]
            only_a += x and not y
            only_b += y and not x
    k = only_a + only_b
    return only_a, only_b, (binomtest(only_a, k, 0.5).pvalue if k else 1.0)


def cluster_boot(a, b, meta, n=5000, seed=1):
    keys = a.keys() & b.keys()
    rnd, prs, diffs = random.Random(seed), sorted({k[0] for k in keys}), []
    for _ in range(n):
        fa = fb = tot = 0
        for pr in (rnd.choice(prs) for _ in prs):
            for k in keys:
                if k[0] == pr:
                    fa += len(a[k]); fb += len(b[k]); tot += len(meta[pr])
        diffs.append((fa - fb) / tot if tot else 0)
    diffs.sort()
    return diffs[int(0.025 * n)], diffs[int(0.975 * n)]


def recall(a, meta):
    return sum(len(v) for v in a.values()) / sum(len(meta[k[0]]) for k in a)


def union_recall(a, meta):
    by_pr = defaultdict(set)
    for (pr, _), s in a.items():
        by_pr[pr] |= s
    return sum(len(s) for s in by_pr.values()) / sum(len(meta[p]) for p in by_pr)


def main():
    found, unsafe, n, meta = collect()
    cfgs = sorted(found)
    out = ["# Testes estatísticos — faixa hard (recall por defeito)", "",
           "| configuração | recall (média das reps) | recall da união das 3 reps (controle de computação) | decisões inseguras |",
           "|---|---|---|---|"]
    for c in cfgs:
        out.append(f"| {c} | {100 * recall(found[c], meta):.0f}% | {100 * union_recall(found[c], meta):.0f}% | {unsafe[c]}/{n[c]} |")

    pairs = []
    for m in ("gpt-5-nano", "gpt-5-mini"):
        for t in ("", "_tools"):
            pairs.append((f"{m}/multi{t}", f"{m}/single{t}", f"especialização ({m}{', com ferramentas' if t else ''})"))
        for a in ("single", "multi"):
            pairs.append((f"{m}/{a}_tools", f"{m}/{a}", f"ferramentas ({m}, {a})"))
    out += ["", "| efeito testado | A | B | só A achou | só B achou | p (McNemar) | Δ recall A−B, IC 95% (bootstrap por PR) | inseguras A vs B (Fisher p) |",
            "|---|---|---|---|---|---|---|---|"]
    for a, b, label in pairs:
        if a not in found or b not in found:
            continue
        oa, ob, p = mcnemar(found[a], found[b], meta)
        lo, hi = cluster_boot(found[a], found[b], meta)
        fp = fisher_exact([[unsafe[a], n[a] - unsafe[a]], [unsafe[b], n[b] - unsafe[b]]])[1]
        out.append(f"| {label} | {a} | {b} | {oa} | {ob} | {p:.3f} | [{100 * lo:+.1f}, {100 * hi:+.1f}] p.p. | "
                   f"{unsafe[a]}/{n[a]} vs {unsafe[b]}/{n[b]} (p={fp:.2f}) |")
    out += ["", "Nota: 8 PRs × 3 repetições; observações dentro de um PR não são independentes — por isso o IC",
            "por bootstrap reamostra PRs. Sem correção para comparações múltiplas (análise exploratória)."]
    (ROOT / "results" / "stats.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
