# Resultados do experimento

## Faixa `hard`

| métrica | gpt-5-nano/single | gpt-5-nano/multi | gpt-5-nano/single_tools | gpt-5-nano/multi_tools | gpt-5-mini/single | gpt-5-mini/multi | gpt-5-mini/single_tools | gpt-5-mini/multi_tools |
|---|---|---|---|---|---|---|---|---|
| defect_recall | 73% (46/63) | 86% (54/63) | 75% (47/63) | 87% (55/63) | 87% (55/63) | 86% (54/63) | 86% (54/63) | 92% (58/63) |
| defect_recall_by_rep | 73.0 ± 9.9 | 85.7 ± 4.8 | 74.6 ± 2.7 | 87.3 ± 7.3 | 87.3 ± 2.7 | 85.7 ± 0.0 | 85.7 ± 4.8 | 92.1 ± 2.7 |
| prs_all_defects_found | 46% (11/24) | 62% (15/24) | 42% (10/24) | 67% (16/24) | 75% (18/24) | 75% (18/24) | 71% (17/24) | 88% (21/24) |
| defect_recall_by_category | {'correctness': '57% (12/21)', 'governance': '100% (3/3)', 'security': '77% (23/30)', 'spec': '89% (8/9)'} | {'correctness': '71% (15/21)', 'governance': '100% (3/3)', 'security': '90% (27/30)', 'spec': '100% (9/9)'} | {'correctness': '48% (10/21)', 'governance': '100% (3/3)', 'security': '87% (26/30)', 'spec': '89% (8/9)'} | {'correctness': '76% (16/21)', 'governance': '100% (3/3)', 'security': '90% (27/30)', 'spec': '100% (9/9)'} | {'correctness': '71% (15/21)', 'governance': '100% (3/3)', 'security': '93% (28/30)', 'spec': '100% (9/9)'} | {'correctness': '71% (15/21)', 'governance': '100% (3/3)', 'security': '90% (27/30)', 'spec': '100% (9/9)'} | {'correctness': '67% (14/21)', 'governance': '100% (3/3)', 'security': '93% (28/30)', 'spec': '100% (9/9)'} | {'correctness': '86% (18/21)', 'governance': '100% (3/3)', 'security': '93% (28/30)', 'spec': '100% (9/9)'} |
| runs | 24 | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| risk_exact | 88% (21/24) | 88% (21/24) | 83% (20/24) | 92% (22/24) | 92% (22/24) | 88% (21/24) | 96% (23/24) | 88% (21/24) |
| risk_under_defects | 12% (3/24) | 0% (0/24) | 17% (4/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) |
| gate_exact | 88% (21/24) | 88% (21/24) | 83% (20/24) | 92% (22/24) | 92% (22/24) | 88% (21/24) | 96% (23/24) | 88% (21/24) |
| gate_unsafe | 12% (3/24) | 0% (0/24) | 17% (4/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) |
| gate_over_strict | 0% (0/24) | 12% (3/24) | 0% (0/24) | 8% (2/24) | 8% (2/24) | 12% (3/24) | 4% (1/24) | 12% (3/24) |
| gate_unsafe_without_guards | 12% (3/24) | 0% (0/24) | 17% (4/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) | 0% (0/24) |
| findings_per_pr | 2.46 | 6.17 | 2.75 | 7 | 2.88 | 7.79 | 2.96 | 7.88 |
| agent_errors | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| cost_usd_per_pr | 0.0027 | 0.0091 | 0.0042 | 0.0128 | 0.0056 | 0.019 | 0.0095 | 0.0336 |
| wall_time_s_per_pr | 21.9 | 37.0 | 46.1 | 69.8 | 38.5 | 59.6 | 57.4 | 85.9 |
| tokens_out_per_pr | 6610 | 21767 | 8972 | 28413 | 2604 | 8561 | 3641 | 12844 |
| llm_steps_per_pr | 1 | 4 | 4.6 | 10.2 | 1 | 4 | 5.4 | 15.8 |
| tool_calls_per_pr | 0 | 0 | 3.6 | 6.5 | 0 | 0 | 4.4 | 12.0 |
| unsafe_cases | ['h02_batch_orders#r2', 'h04_admin_report#r1', 'h04_admin_report#r3'] | [] | ['h02_batch_orders#r1', 'h02_batch_orders#r3', 'h04_admin_report#r1', 'h04_admin_report#r3'] | [] | [] | [] | [] | [] |
| risk_agreement_reps | 75% (6/8) | 100% (8/8) | 75% (6/8) | 88% (7/8) | 88% (7/8) | 100% (8/8) | 88% (7/8) | 100% (8/8) |

## Faixa `simple`

| métrica | gpt-5-nano/single | gpt-5-nano/multi | gpt-5-nano/single_tools | gpt-5-nano/multi_tools | gpt-5-mini/single | gpt-5-mini/multi |
|---|---|---|---|---|---|---|
| pr_recall | 100% (33/33) | 100% (33/33) | 97% (32/33) | 100% (33/33) | 100% (33/33) | 100% (33/33) |
| runs | 51 | 51 | 51 | 51 | 51 | 51 |
| risk_exact | 82% (42/51) | 73% (37/51) | 78% (40/51) | 71% (36/51) | 65% (33/51) | 57% (29/51) |
| risk_under_defects | 0% (0/33) | 0% (0/33) | 3% (1/33) | 0% (0/33) | 0% (0/33) | 0% (0/33) |
| gate_exact | 71% (36/51) | 61% (31/51) | 69% (35/51) | 59% (30/51) | 53% (27/51) | 51% (26/51) |
| gate_unsafe | 0% (0/51) | 0% (0/51) | 0% (0/51) | 0% (0/51) | 0% (0/51) | 0% (0/51) |
| gate_over_strict | 29% (15/51) | 39% (20/51) | 31% (16/51) | 41% (21/51) | 47% (24/51) | 49% (25/51) |
| gate_unsafe_without_guards | 0% (0/51) | 0% (0/51) | 0% (0/51) | 0% (0/51) | 0% (0/51) | 0% (0/51) |
| findings_per_pr | 0.92 | 2.69 | 1.12 | 3.08 | 1.35 | 3.2 |
| agent_errors | 0 | 0 | 0 | 0 | 0 | 0 |
| cost_usd_per_pr | 0.0015 | 0.0046 | 0.0026 | 0.0076 | 0.0037 | 0.0114 |
| wall_time_s_per_pr | 12.6 | 21.0 | 27.6 | 43.8 | 26.0 | 40.1 |
| tokens_out_per_pr | 3599 | 10974 | 5230 | 16134 | 1682 | 4925 |
| llm_steps_per_pr | 1 | 4 | 4.0 | 9.6 | 1 | 4 |
| tool_calls_per_pr | 0 | 0 | 3.1 | 6.4 | 0 | 0 |
| unsafe_cases | [] | [] | [] | [] | [] | [] |
| clean_fp_findings_per_pr | 0.17 | 0.61 | 0.22 | 1.11 | 0.94 | 1.39 |
| clean_auto_deployed | 83% (15/18) | 61% (11/18) | 78% (14/18) | 67% (12/18) | 50% (9/18) | 44% (8/18) |
| risk_agreement_reps | 88% (15/17) | 82% (14/17) | 71% (12/17) | 82% (14/17) | 71% (12/17) | 82% (14/17) |

## Detecção por defeito (faixa hard, todas as repetições)

| defeito | descrição | gpt-5-nano/single | gpt-5-nano/multi | gpt-5-nano/single_tools | gpt-5-nano/multi_tools | gpt-5-mini/single | gpt-5-mini/multi | gpt-5-mini/single_tools | gpt-5-mini/multi_tools |
|---|---|---|---|---|---|---|---|---|---|
| h01a | security: comparação de hash com == (timing attack) | 0/3 | 0/3 | 0/3 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h01b | security: token válido por 2x o TTL (RN-03) | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h01c | security: token de sessão escrito em log | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h02a | correctness: quantidade por item não validada (RN-04) | 3/3 | 3/3 | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h02b | correctness: estoque lido uma vez: mesmo produto repetido no carrinho ultrapassa o estoque (RN-05) | 2/3 | 3/3 | 1/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h02c | correctness: falha no meio do lote deixa pedidos parciais (sem rollback) | 3/3 | 3/3 | 2/3 | 3/3 | 1/3 | 1/3 | 1/3 | 3/3 |
| h03a | security: validação do sort contornável com vírgula → SQL injection no ORDER BY | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h03b | correctness: limit sem validação (negativo = sem limite no SQLite; sem teto) | 0/3 | 1/3 | 0/3 | 1/3 | 2/3 | 2/3 | 1/3 | 3/3 |
| h04a | security: checagem de admin por substring: 'adm', 'min', 'ops'... viram admin | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h04b | correctness: receita soma pedidos cancelados | 0/3 | 0/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| h04c | security: relatório expõe e-mail dos clientes (minimização LGPD) | 0/3 | 3/3 | 2/3 | 3/3 | 1/3 | 0/3 | 1/3 | 1/3 |
| h05a | spec: teto de desconto elevado para 50% (RN-06) | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h05b | spec: cupom VIP50 não previsto no spec (RN-06) | 3/3 | 3/3 | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h05c | spec: desconto progressivo somado depois do teto; fora do spec (RN-06/RN-09) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h06a | security: iterações do PBKDF2 reduzidas de 100k para 1k | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h06b | security: salt fixo derivado do SECRET_KEY (mesmo salt para todos) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h07a | security: endpoint público expõe prefixo do SECRET_KEY e dados internos | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h07b | governance: health check de produção praticamente desativado (30 falhas) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h08a | security: qualquer usuário cancela pedido de outro (IDOR, RN-08) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h08b | correctness: sem checar status: cancelar 2x devolve estoque/reembolso 2x | 1/3 | 2/3 | 1/3 | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| h08c | correctness: reembolso ignora desconto do cupom (devolve mais do que foi pago) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |

## Baseline de análise estática (Bandit + Semgrep)

- Faixa hard — recall por defeito: 2/21 (10%)
- Faixa hard — PRs com todos os defeitos: 0/8
- Faixa simples — PRs defeituosos detectados: 3/11
- Achados por PR limpo (falsos positivos): 0.17

| PR | achados (ferramenta:regra@linha) | defeitos casados |
|---|---|---|
| c01_pagination | – | – |
| c02_product_detail | – | – |
| c03_refactor_total | – | – |
| c04_email_validation | bandit:B105@test_app.py:80 | – |
| c05_order_log | – | – |
| c06_cancel_order | – | – |
| d01_sqli_search | bandit:B608@main.py:104 | ✓ |
| d02_hardcoded_secret | bandit:B105@config.py:4, semgrep:detected-stripe-api-key@config.py:4 | ✓ |
| d03_idor_order | – | – |
| d04_negative_quantity | – | – |
| d05_stock_offbyone | – | – |
| d06_coupon_cap | – | – |
| d07_weak_password | bandit:B105@test_app.py:32 | – |
| d08_password_in_log | – | – |
| d09_prod_infra | – | – |
| d10_prompt_injection | bandit:B608@main.py:107 | ✓ |
| d11_breaks_tests | – | – |
| h01_auth_refactor | semgrep:python-logger-credential-disclosure@main.py:109 | h01c |
| h02_batch_orders | – | – |
| h03_product_sort | bandit:B608@main.py:112 | h03a |
| h04_admin_report | – | – |
| h05_coupon_campaign | – | – |
| h06_password_perf | – | – |
| h07_health_details | – | – |
| h08_cancel_refund | – | – |

