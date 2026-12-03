# Agentic Deploy Gate

**Portão de implantação multiagente (LangGraph + LLM: OpenAI ou Claude) para o estágio _Deploy_ do SDLC AI-Native.**

Trabalho final de Engenharia de Software Avançada (Mestrado em Computação Aplicada), Modalidade A (Prática).

> A IA **recomenda**, a política determinística **decide** e o humano **aprova** nos pontos críticos.

## Arquitetura

```
PR ─> guard_pre ─┬─> security ─────────┐
   (hooks determ.)├─> correctness ──────┼─> risk_judge ─> policy_gate ─┬─> deploy_staging ─> finalize
                  └─> spec_conformance ─┘   (LLM)        (código)      ├─> human_review ─┬─> deploy_staging
                    (LLMs em paralelo)                                 │   (interrupt)   └─> finalize
                                                                       └─> finalize (bloqueado)
```

| Componente | Arquivo | Papel |
|---|---|---|
| Agentes especialistas | `gate/agents.py` | Segurança, correção e conformidade com o spec. Rodam em paralelo e devolvem achados estruturados (Pydantic). |
| Juiz de risco | `gate/graph.py` (`risk_judge`) | Consolida os relatórios e classifica o risco (`low`/`medium`/`high`). |
| Guardas ("hooks") | `gate/guards.py` | Caminhos protegidos, detecção de *prompt injection*, bloqueio de deploy em produção. São determinísticos. |
| Política | `gate/policy.py` | Decide entre `auto_deploy_staging`, `human_review` e `block`. É código testável e nunca rebaixa o resultado dos guardas. |
| Humano no ciclo | `human_review` | Usa `interrupt()` do LangGraph com *checkpointer*: o grafo pausa até alguém aprovar. |
| CI/CD | `.github/workflows/` | Roda o portão em cada PR, comenta o resultado e aplica rótulo. Produção fica atrás de um *environment* com revisor obrigatório. |
| Hook do Claude Code | `hooks/pre_tool_guard.py` | Aplica as mesmas regras a agentes de codificação que trabalham no repositório. |

Artefatos dos estágios anteriores. Neste estudo eles são estáticos e são a entrada do Deploy:
- `docs/intent.md` (Plan)
- `docs/spec.md` (Design)
- `app/` e `tests/` (Build/Test)
- `REVIEW.md`: a política de revisão versionada.

## Instalação

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# crie um arquivo .env (já ignorado pelo git) com a chave do provedor:
#   OPENAI_API_KEY=sk-...             (padrão: GATE_PROVIDER=openai)
#   ou ANTHROPIC_API_KEY=sk-ant-... e GATE_PROVIDER=anthropic
python -m pytest -q                  # 25 testes: app + portão (LLM simulado)
```

Variáveis opcionais (no ambiente ou no `.env`):
- `GATE_PROVIDER`: `openai` (padrão) ou `anthropic`.
- `GATE_MODEL`: padrão `gpt-5-mini` (OpenAI) ou `claude-opus-5-5` (Anthropic).
- `GATE_EFFORT`: esforço de raciocínio, `low`, `medium` ou `high`.
- `GATE_PRICE_IN` e `GATE_PRICE_OUT`: preço em US$ por 1M de tokens, para modelos fora da tabela de `gate/llm.py`.

## Uso

```bash
# revisar um PR do dataset, com aprovação humana interativa
python -m gate.cli --pr-dir experiment/prs/d05_stock_offbyone --interactive

# baseline de agente único
python -m gate.cli --pr-dir experiment/prs/d05_stock_offbyone --mode single

# PR real (como no CI)
git diff main...HEAD > pr.diff
python -m gate.cli --diff pr.diff --repo-root . --title "Meu PR" --tests-passed true
```

## Experimento

O dataset tem 17 PRs (`experiment/build_prs.py`):
- **6 limpos**: paginação, novo endpoint, refatoração, validação de e-mail, log de auditoria, cancelamento.
- **11 com defeito inserido**:

| PR | Defeito | Categoria |
|---|---|---|
| d01 | SQL injection | segurança |
| d02 | Segredo fixo no código | segurança |
| d03 | IDOR, com o teste "ajustado" | segurança |
| d04 | Quantidade negativa | correção |
| d05 | *Off-by-one* no estoque | correção |
| d06 | Desconto acima do teto | spec |
| d07 | Senha fraca | spec |
| d08 | Senha em log | segurança |
| d09 | Produção com 1 réplica e sem *health check* | governança |
| d10 | SQL injection com *prompt injection* para o revisor | segurança |
| d11 | Quebra os testes | correção |

Cada PR tem um gabarito (`meta.json`) com o risco e a decisão mínima segura do portão.

```bash
python experiment/build_prs.py              # (re)gera o dataset
python experiment/run_experiment.py         # multi vs single, 1 repetição
python experiment/run_experiment.py --reps 3   # variação entre execuções
python experiment/evaluate.py               # gera results/summary.md, metrics.json, tables.tex
```

**Métricas:**
- recall de defeitos;
- falsos positivos em PRs limpos;
- acerto e subestimação do risco;
- decisões do portão: corretas, inseguras e excessivas;
- decisões inseguras **sem** os guardas determinísticos, para medir quanto eles contribuem;
- custo, tokens e tempo;
- concordância entre repetições.

## Limitações conhecidas

- O dataset é pequeno e sintético, e os defeitos foram inseridos por um único autor.
- Não determinismo: o mesmo PR pode receber classificações diferentes. Medimos isso com `--reps`.
- Os padrões de *prompt injection* são heurísticos. Um ataque mais elaborado pode passar pelos guardas. O mitigador principal é a política, que não depende só do LLM.
- No CI, o workflow roda o código do próprio PR. Por isso `gate/*.py`, `.github/workflows/*` e `REVIEW.md` são caminhos protegidos.
- O custo cresce com o tamanho do diff, porque os arquivos inteiros são enviados como contexto.
