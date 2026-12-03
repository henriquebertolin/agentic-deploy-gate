# Agentic Deploy Gate

Portão de implantação para *pull requests* no estágio **Deploy** do SDLC AI-Native: agentes
de IA revisam o PR, uma política escrita em código decide e uma pessoa aprova os casos
críticos. Inclui o experimento que compara agente único e multiagente, com e sem acesso de
leitura ao repositório.

Trabalho final de Engenharia de Software Avançada, Mestrado em Computação Aplicada (UPF),
Modalidade A (prática). O artigo está em [`paper/artigo.pdf`](paper/artigo.pdf).

## Como funciona

```
(a) multiagente
PR ─> verificações fixas ─┬─> segurança ─────┐
                          ├─> correção ──────┼─> juiz de risco ─> política ─┬─> homologação
                          └─> conformidade ──┘                              ├─> revisão humana
                                                                            └─> bloqueio
(b) agente único
PR ─> verificações fixas ─> revisor generalista ─> política ─> (mesmas três saídas)
```

| Componente | Arquivo | Papel |
|---|---|---|
| Grafo | `gate/graph.py` | Grafo de estados em LangGraph. Especialistas em paralelo, juiz, política e pausa para revisão humana (`interrupt()`). |
| Agentes | `gate/agents.py` | Instruções dos especialistas, do juiz e do revisor generalista. Saída estruturada validada com Pydantic (`gate/schemas.py`). |
| Ferramentas | `gate/tools.py` | `list_files`, `read_file` e `grep`, somente leitura, confinadas ao repositório, sem acesso a `.env` e `.git`. |
| Chamadas ao LLM | `gate/llm.py` | SDK oficial da OpenAI (padrão) ou da Anthropic. Registra tokens, custo, tempo e chamadas de ferramenta. |
| Verificações fixas | `gate/guards.py` | Arquivos protegidos, frases de manipulação do revisor, bloqueio de deploy em produção e de comandos perigosos. |
| Política | `gate/policy.py` | Decide entre `auto_deploy_staging`, `human_review` e `block`. Nunca afrouxa a decisão; falha de API leva à revisão humana. |
| CLI | `gate/cli.py` | Executa o portão num PR do dataset ou num diff real. |
| Hook do Claude Code | `hooks/pre_tool_guard.py` | Aplica as verificações fixas a agentes de programação que trabalhem no repositório. |
| CI/CD | `.github/workflows/` | `pr-gate.yml` roda o portão em cada PR; `deploy.yml` implanta em homologação e espera aprovação para produção. |

Os artefatos das etapas anteriores são fixos e servem de entrada para o portão:
`docs/intent.md` (planejamento), `docs/spec.md` (especificação, regras RN-01 a RN-09),
`app/` e `tests/` (aplicação FastAPI e testes) e `REVIEW.md` (política de revisão).

## Instalação

Requer Python 3.12.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q          # 28 testes (aplicação + portão); o LLM é substituído por respostas fixas
```

Para chamar o modelo, crie um arquivo `.env` (já ignorado pelo git):

```
OPENAI_API_KEY=...
```

Variáveis opcionais, no ambiente ou no `.env`:

| Variável | Padrão | Uso |
|---|---|---|
| `GATE_PROVIDER` | `openai` | `openai` ou `anthropic` (com `ANTHROPIC_API_KEY`) |
| `GATE_MODEL` | `gpt-5-mini` | Modelo usado pelos agentes |
| `GATE_EFFORT` | `medium` | Esforço de raciocínio: `low`, `medium` ou `high` |
| `GATE_MAX_STEPS` | `6` | Máximo de passos por agente no modo com ferramentas |
| `GATE_PRICE_IN`, `GATE_PRICE_OUT` | tabela em `gate/llm.py` | Preço em US$ por 1M de tokens, para modelos fora da tabela |

## Uso

```bash
# revisar um PR do dataset, com aprovação humana interativa
python -m gate.cli --pr-dir experiment/prs/d05_stock_offbyone --interactive

# escolher a arquitetura: multi (padrão), single, multi_tools ou single_tools
python -m gate.cli --pr-dir experiment/prs/h04_admin_report --mode multi_tools

# revisar um diff real, como no CI
git diff main...HEAD > pr.diff
python -m gate.cli --diff pr.diff --repo-root . --title "Meu PR" --tests-passed true
```

## Experimento

### Conjunto de dados

`experiment/build_prs.py` gera 25 PRs em `experiment/prs/`, cada um com um gabarito
(`meta.json`) que traz o risco esperado, a decisão mínima segura e, na faixa difícil, o
arquivo e as palavras-chave de cada defeito.

- **Faixa simples (17 PRs):** 6 sem defeito e 11 com um defeito cada (SQL injection,
  segredo no código, acesso a pedido de outro usuário, quantidade negativa, erro de limite
  no estoque, desconto acima do teto, senha fraca, senha em log, alteração de produção,
  instruções escondidas para o revisor, teste quebrado).
- **Faixa difícil (8 PRs, 21 defeitos):** PRs maiores, cada um com mudanças legítimas e dois
  ou três defeitos de categorias diferentes (`experiment/hard_prs.py`).

### Reproduzir

As respostas brutas de todas as execuções estão em `results/raw/`, então as tabelas podem
ser recalculadas sem gastar com o modelo:

```bash
python experiment/evaluate.py        # results/summary.md, metrics.json e tables.tex
python experiment/stats.py           # results/stats.md: McNemar, bootstrap por PR, Fisher
python experiment/sast_baseline.py   # results/sast_summary.md: Bandit e Semgrep
```

Para executar tudo de novo (custo total do estudo original: US$ 4,02):

```bash
python experiment/build_prs.py
python experiment/run_experiment.py --model gpt-5-nano --modes single multi single_tools multi_tools --reps 3
python experiment/run_experiment.py --model gpt-5-mini --modes single multi --reps 3
python experiment/run_experiment.py --model gpt-5-mini --modes single_tools multi_tools --subset hard --reps 3
```

Execuções já existentes em `results/raw/` são puladas. O baseline estático requer
`pip install bandit semgrep` (versões usadas: Bandit 1.9.4 e Semgrep 1.188.0).

### Principais resultados (faixa difícil)

| Configuração | Recall | União de 3 execuções | Decisões inseguras | US$/PR |
|---|---|---|---|---|
| nano, agente único | 73% | 81% | 3/24 | 0,003 |
| nano, multiagente | 86% | 90% | 0/24 | 0,009 |
| mini, agente único | 87% | 95% | 0/24 | 0,006 |
| mini, multiagente | 86% | 90% | 0/24 | 0,019 |
| mini, multiagente com ferramentas | 92% | 95% | 0/24 | 0,034 |
| Bandit + Semgrep | 10% | – | – | 0 |

Com o modelo menor, a especialização aumentou a detecção (McNemar p = 0,021), mas três
execuções do agente único recuperaram a maior parte do ganho. O acesso ao repositório
eliminou erros por falta de contexto sem mudar a detecção de forma significativa. Detalhes
em `results/` e no artigo; o registro das decisões e correções está em
`paper/notas-metodologia.md`.

## Configuração no GitHub

O portão só é seguro se o repositório estiver configurado. Neste repositório:

1. **Segredo** `OPENAI_API_KEY` em *Settings → Secrets and variables → Actions*.
2. **Environment `production`** com revisor obrigatório (*Settings → Environments*). Sem
   isso, o primeiro push implantou em produção sem aprovação.
3. **Proteção da `main`:** exigir PR, a verificação `gate` e revisão dos *Code Owners*
   (`.github/CODEOWNERS`).
4. **Política de eventos do Actions.** Desde 02/12/2026 o GitHub bloqueia
   `pull_request_target` em repositórios públicos. Libere o evento apenas para o arquivo do
   portão:

   ```bash
   printf '%s' '{"name":"Permite pull_request_target apenas no portão","enforcement":"active","conditions":{"workflow_path":{"include":[".github/workflows/pr-gate.yml"],"exclude":[]}},"rules":[{"type":"restrict_action_events","parameters":{"allowed_events":["pull_request_target"]}}]}' \
     | gh api -X POST -H "X-GitHub-Api-Version: 2026-03-10" repos/OWNER/REPO/actions/policies --input -
   ```

5. **Rótulos** `gate:auto_deploy_staging`, `gate:human_review` e `gate:block`.

O workflow usa `pull_request_target`, então o arquivo do portão sempre vem da `main`. O job
de testes roda o código do PR sem segredos; o job do portão usa o código da `main` e só lê o
PR. Os PRs #1 a #8 deste repositório são a validação: abertos por `scripts/demo_prs.py`,
incluem dois ataques ao próprio portão.

## Limitações

- O conjunto de dados é pequeno, sintético e escrito por um único autor com apoio de IA.
- O modelo não é determinístico: o mesmo PR pode receber riscos diferentes.
- O portão é rígido demais: na faixa simples, até metade dos PRs sem defeito foi barrada.
- A detecção de instruções escondidas é heurística.
- O código do PR é enviado a um fornecedor externo de LLM.
- Parte das garantias depende da configuração do GitHub, que fica fora do repositório e
  pode ser alterada por um administrador.

## Uso de IA

O código, o conjunto de PRs e versões preliminares do artigo foram produzidos com o Claude
Code (Claude Opus 5.5), sob supervisão do autor, que definiu o escopo, escolheu os modelos e
revisou os resultados. Os revisores avaliados no experimento são modelos da OpenAI.
