# Baseline de análise estática (Bandit + Semgrep)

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
