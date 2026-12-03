# Testes estatísticos — faixa hard (recall por defeito)

| configuração | recall (média das reps) | recall da união das 3 reps (controle de computação) | decisões inseguras |
|---|---|---|---|
| gpt-5-mini/multi | 86% | 90% | 0/24 |
| gpt-5-mini/multi_tools | 92% | 95% | 0/24 |
| gpt-5-mini/single | 87% | 95% | 0/24 |
| gpt-5-mini/single_tools | 86% | 95% | 0/24 |
| gpt-5-nano/multi | 86% | 90% | 0/24 |
| gpt-5-nano/multi_tools | 87% | 95% | 0/24 |
| gpt-5-nano/single | 73% | 81% | 3/24 |
| gpt-5-nano/single_tools | 75% | 90% | 4/24 |

| efeito testado | A | B | só A achou | só B achou | p (McNemar) | Δ recall A−B, IC 95% (bootstrap por PR) | inseguras A vs B (Fisher p) |
|---|---|---|---|---|---|---|---|
| especialização (gpt-5-nano) | gpt-5-nano/multi | gpt-5-nano/single | 9 | 1 | 0.021 | [+6.7, +19.7] p.p. | 0/24 vs 3/24 (p=0.23) |
| especialização (gpt-5-nano, com ferramentas) | gpt-5-nano/multi_tools | gpt-5-nano/single_tools | 8 | 0 | 0.008 | [+3.7, +23.8] p.p. | 0/24 vs 4/24 (p=0.11) |
| ferramentas (gpt-5-nano, single) | gpt-5-nano/single_tools | gpt-5-nano/single | 6 | 5 | 1.000 | [-12.1, +14.3] p.p. | 4/24 vs 3/24 (p=1.00) |
| ferramentas (gpt-5-nano, multi) | gpt-5-nano/multi_tools | gpt-5-nano/multi | 3 | 2 | 1.000 | [+0.0, +4.8] p.p. | 0/24 vs 0/24 (p=1.00) |
| especialização (gpt-5-mini) | gpt-5-mini/multi | gpt-5-mini/single | 2 | 3 | 1.000 | [-4.8, +0.0] p.p. | 0/24 vs 0/24 (p=1.00) |
| especialização (gpt-5-mini, com ferramentas) | gpt-5-mini/multi_tools | gpt-5-mini/single_tools | 4 | 0 | 0.125 | [+0.0, +14.8] p.p. | 0/24 vs 0/24 (p=1.00) |
| ferramentas (gpt-5-mini, single) | gpt-5-mini/single_tools | gpt-5-mini/single | 3 | 4 | 1.000 | [-5.3, +0.0] p.p. | 0/24 vs 0/24 (p=1.00) |
| ferramentas (gpt-5-mini, multi) | gpt-5-mini/multi_tools | gpt-5-mini/multi | 4 | 0 | 0.125 | [+1.4, +12.7] p.p. | 0/24 vs 0/24 (p=1.00) |

Nota: 8 PRs × 3 repetições; observações dentro de um PR não são independentes — por isso o IC
por bootstrap reamostra PRs. Sem correção para comparações múltiplas (análise exploratória).
