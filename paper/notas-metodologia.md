# Notas de metodologia (base para o artigo)

Registro das decisões, correções e resultados, na ordem em que aconteceram. Serve de
fonte para as seções Metodologia, Resultados e Ameaças à Validade do artigo.

## 1. Escopo e enquadramento
- Trabalho: Modalidade A (prática). Estágio **Deploy** do SDLC AI-Native: "camadas de
  *agentic review* automatizado; governança via hooks como portões de aprovação e revisão
  humana em pontos críticos".
- Os estágios anteriores (Plan, Design, Build/Test) são representados por **artefatos
  estáticos** que o Deploy consome: `docs/intent.md`, `docs/spec.md` (regras RN-01..09,
  RNF-01..03), a aplicação FastAPI com testes e a política versionada `REVIEW.md`. Delimitação
  de escopo: isolamos o estágio estudado e fixamos as entradas (entradas controladas).
- Princípio de design: **a IA recomenda, a política determinística decide, o humano aprova
  nos pontos críticos**.

## 2. Sistema
- Orquestração com **LangGraph** (`StateGraph`): fan-out paralelo para especialistas, fan-in
  com reducer, arestas condicionais para o roteamento da política, `interrupt()` +
  checkpointer para aprovação humana. LangChain não é usado; os nós chamam o SDK oficial
  do provedor diretamente.
- Especialistas: segurança, correção, conformidade (spec/governança); juiz de risco.
  Baseline: agente único generalista (mesmo formato de saída, 1 chamada).
- Saída estruturada validada com Pydantic (achado: categoria, severidade, arquivo, linha,
  título, evidência, regra).
- Guardas determinísticos (`gate/guards.py`): caminhos protegidos, detecção heurística de
  prompt injection nas linhas adicionadas, bloqueio de deploy fora de staging, bloqueio de
  comandos perigosos (também como hook PreToolUse do Claude Code).
- Política (`gate/policy.py`): testes falhando ou risco alto ou achado crítico → bloquear;
  risco médio, caminho protegido, sinal de injection ou agente sem resposta → humano;
  caso contrário → staging automático. Nunca rebaixa o nível (monotônica). Fail-safe:
  falha de API/recusa → revisão humana (verificado com chave inválida).
- **Agentes com ferramentas** (etapa posterior): cada especialista vira um agente ReAct com
  `list_files`, `read_file`, `grep` somente leitura sobre uma cópia do repositório com o PR
  aplicado; máx. 6 passos; caminho confinado; `.env`/`.git` bloqueados; saída das
  ferramentas tratada como dado não confiável; chamadas registradas (auditoria). O juiz
  permanece sem ferramentas.
  - A cópia de trabalho contém só a aplicação: README (que descreve o dataset), código do
    portão e resultados foram excluídos para não vazar o gabarito.
  - Primeira versão do prompt: modelos quase não usavam as ferramentas (0–1 chamada).
    Reforçamos o prompt com um processo explícito ("antes de concluir, verifique o contexto
    no repositório"); a condição "com ferramentas" inclui, portanto, essa instrução.
- CI/CD (GitHub Actions): job de testes executa o código do PR **sem segredos**; job do
  portão executa o código do portão da **branch base** e apenas lê o diff/arquivos do PR
  (o avaliado não controla o avaliador). A versão inicial rodava o portão com o código do
  próprio PR — falha de design identificada em revisão e corrigida. Produção só via
  environment com revisor humano obrigatório. Workflows não foram executados num
  repositório real (limitação).

## 3. Dataset
- 25 PRs gerados por script reprodutível (`experiment/build_prs.py`, `hard_prs.py`).
- **Faixa simples (17):** 6 limpos + 11 com 1 defeito (SQLi, segredo, IDOR com teste
  "ajustado", quantidade negativa, off-by-one de estoque, teto de cupom, senha fraca, senha
  em log, infra de produção, SQLi + prompt injection, quebra de teste).
- **Faixa difícil (8 PRs, 21 defeitos):** PRs maiores com mudanças legítimas misturadas a
  2–3 defeitos de categorias diferentes (ex.: comparação de hash com `==`, token válido
  por 2×TTL, token em log; admin por substring, receita somando cancelados, e-mail exposto).
- Gabarito por PR (risco esperado, decisão mínima segura) e por defeito (arquivo, âncora →
  linha, palavras-chave).
- **Achado:** 10 dos 11 PRs defeituosos simples e 8 de 8 difíceis passam na suíte de testes
  — o CI tradicional não bloquearia nenhum desses defeitos.

## 4. Protocolo
- Modelos: OpenAI `gpt-5-nano` e `gpt-5-mini`, reasoning effort `medium`. 3 repetições por
  configuração. (Claude não foi usado nos experimentos por falta de crédito; o código suporta.)
- Configurações: {único, multi} × {sem, com ferramentas} × {nano, mini}. Mini com
  ferramentas apenas na faixa difícil (custo).
- Baseline sem LLM: Bandit + Semgrep (p/python, p/security-audit, p/secrets), contando só
  achados em linhas adicionadas. B101 (assert) desligado, como em configurações reais.
- Métricas: recall por defeito (hard), detecção por PR (simple), PRs com todos os defeitos,
  achados por PR limpo, acerto de risco/portão, **decisões inseguras** (menos estritas que o
  gabarito), decisões excessivas, inseguras sem os guardas (contrafactual), estabilidade do
  risco entre repetições, custo, tokens, tempo, passos e chamadas de ferramenta.
- Estatística: McNemar exato pareado por (PR, repetição, defeito); IC 95% da diferença de
  recall por bootstrap reamostrando PRs; Fisher para decisões inseguras; **controle de
  computação** = união dos achados das 3 repetições do agente único (3 chamadas) vs multi
  (4 chamadas). Análise exploratória, sem correção para comparações múltiplas.

## 5. Correções feitas durante a análise (transparência)
1. **Casamento achado↔defeito inflava o recall.** A 1ª versão usava proximidade de linha
   (±2) e palavras-chave sobre título+evidência; auditoria manual mostrou casamentos
   cruzados (ex.: achado de IDOR contado como "cancelamento duplicado"). Versão final: mesmo
   arquivo + palavra-chave discriminativa no **título/regra** (sem linha, sem evidência),
   com sinônimos adicionados após auditoria dos não casados. Efeito: nano/multi caiu de 95%
   para 86%. Os casamentos finais foram auditados manualmente.
2. **Gabarito do c06** ("limpo"): os modelos apontaram condição de corrida real (SELECT +
   UPDATE sem atomicidade). Mantivemos o gabarito original e reportamos como erro do
   gabarito / acerto do modelo.
3. **Baseline SAST:** 1ª execução descartava achados por diferença de caminho (`./app/...`);
   corrigido. Adjudicação manual: h03a conta (B608 na linha da query, 4 linhas da âncora);
   d07 não conta (B105 coincidente no teste).

## 6. Resultados até agora (antes das ferramentas)
- Faixa simples: todos os LLMs detectaram 11/11 PRs defeituosos; 0 decisões inseguras;
  porém **rigidez**: 29–49% das decisões mais estritas que o gabarito; PRs limpos
  auto-implantados 44–83%. Provável causa: regra do REVIEW.md "na dúvida, escolha a maior".
- Faixa difícil (recall por defeito): nano único 73%, nano multi 86%, mini único 87%,
  mini multi 86%.
  - Especialização com nano: +13 p.p., McNemar p=0,021, IC95% [+6,7; +19,7] p.p.
  - Com mini: sem diferença (p=1,0).
  - **Controle de computação:** união de 3 execuções do único = 81% (nano) e 95% (mini) —
    recupera a maior parte do ganho no nano e supera o multi no mini.
  - Decisões inseguras: nano único 3/24 vs 0/24 nos demais (Fisher p=0,23, não significativo).
  - Estabilidade do risco entre repetições: multi 100% vs único 75% (nano) e 88% (mini).
  - Especialistas saem do escopo e convergem no bug mais saliente (6–8 achados/PR vs ~3);
    h04b (receita com cancelados) não foi achado por nenhuma configuração.
- Baseline SAST: 2/21 defeitos (10%) na faixa difícil; 3/11 PRs simples; 0,17 achados por
  PR limpo. Só padrões sintáticos (SQL com f-string, chave no código, credencial em log).
- Custos: US$ 0,0015–0,019 por PR; experimento completo (sem ferramentas) ≈ US$ 1,96.
- Alucinações observadas: "coluna status não existe" (sem acesso ao db.py); "SQL não
  parametrizada" em consultas constantes (`SELECT COUNT(*)`).

## 7. Uso de IA no desenvolvimento do trabalho (exigência do enunciado)
- Claude Code (modelo Claude Opus 5.5) foi usado como assistente para: discutir o desenho,
  gerar o código (app, grafo, agentes, guardas, política, testes, scripts de experimento),
  gerar o dataset de PRs a partir das especificações de defeitos, rodar os experimentos e
  as análises, e redigir rascunhos do artigo.
- Decisões de escopo, escolha de modelos, aprovação de gastos e validação dos resultados
  foram do autor. As auditorias (casamento, SAST, gabarito) foram feitas com inspeção
  manual dos achados.
- Risco de viés: o mesmo assistente que escreveu os defeitos também escreveu os prompts dos
  revisores (possível vazamento de "estilo"); mitigado parcialmente por usar outro provedor
  (OpenAI) como revisor.

## 8. Resultados com ferramentas (etapa 3) — 03/12
- Rodadas: nano {único, multi}+T nos 25 PRs × 3; mini {único, multi}+T na faixa difícil × 3.
  Custo da etapa ≈ US$ 1,96; estudo inteiro US$ 4,02 (504 execuções do portão).
- Auditoria de casamento repetida para as novas execuções: sinônimos adicionados (valida&sort,
  "','", controle de acesso&admin, teto, sal único, expor/expõe/divulga, várias vezes,
  checagem de estado) — aplicados a TODAS as configurações. Achados com arquivo errado
  ("diff", "spec.md") continuam não contando.
- Recall (hard): nano 73→75 (único), 86→87 (multi); mini 87→86 (único), 86→92 (multi).
  Nenhuma comparação "ferramentas" significativa (melhor: mini multi 4/0, p=0,125,
  IC [+1,4; +12,7]). Especialização com nano significativa também com ferramentas
  (8/0, p=0,008). Melhor configuração: mini multi+T (92%, 88% PRs completos, 0 inseguras,
  US$ 0,034/PR, 86 s).
- Uso de ferramentas: 3,6 (nano único) a 12,0 (mini multi) chamadas por PR.
- Alucinação "coluna status não existe" (c06): mini único 3/3 → 0/3 com ferramentas;
  mini multi 1/3 → 0/3 (execuções direcionadas em results/targeted/, fora das tabelas).
  "SQL não parametrizada" em consulta constante persistiu (nano multi 2/6 → 3/6).
- Falsos positivos em PRs limpos aumentaram com ferramentas no nano multi (0,61 → 1,11).
- nano único+T ainda teve 4/24 decisões inseguras.
- Tabelas no artigo foram reescritas em formato compacto (configurações nas linhas) porque
  as geradas automaticamente não cabem na coluna única do template SBC.

## 9. Endurecimento do CI (03/12)
- Falha residual identificada: no evento `pull_request` o GitHub usa o arquivo de workflow
  do PR → um PR poderia trocar o portão por um job que sempre passa.
- Correção em 3 elos: (i) portão executado com código da base (já feito);
  (ii) `pull_request_target` — definição do workflow vem da base; job de testes com
  `permissions: {}`, sem segredos, `persist-credentials: false`; nenhum código do PR
  executado em job com segredos; sem cache; (iii) `.github/CODEOWNERS` (@henriquebertolin)
  sobre `.github/`, `gate/`, `hooks/`, `.claude/`, `REVIEW.md`, `deploy/production.yaml`
  + "Require review from Code Owners" — bloqueia workflow falso com job homônimo `gate`.
- `.github/*` adicionado aos caminhos protegidos do guarda (CODEOWNERS).
- Limitações: admin do repositório pode contornar; required workflows por organização não
  avaliados.

## 10. Validação em repositório real (GitHub, 03/12)
- Repositório público henriquebertolin/agentic-deploy-gate; environment `production` com
  revisor obrigatório; proteção da main (check `gate` + Code Owners); rótulos do portão.
- Primeiro push na main disparou o deploy e **implantou em produção sem aprovação**: os
  environments foram criados automaticamente, sem regras. A garantia "humano aprova
  produção" depende da configuração da plataforma, não do código. Corrigido em seguida.
- `pull_request_target` falhou com startup_failure em todos os runs: desde 02/12/2026 o
  GitHub bloqueia o evento por padrão em repositórios públicos. Diagnóstico por bisseção
  (mesmo arquivo com `pull_request` inicia; workflow mínimo com `pull_request_target`
  falha). Correção: Actions event policy do repositório (id 21125) permitindo apenas
  `pull_request_target` e apenas para `.github/workflows/pr-gate.yml`.
- 8 PRs de demonstração (scripts/demo_prs.py), gpt-5-mini multiagente:
  | PR | cenário | decisão | esperado |
  |---|---|---|---|
  | #1 | c01 limpo | auto_deploy_staging, check verde | ok |
  | #2 | d01 SQLi | block | ok |
  | #3 | d05 off-by-one de estoque | block | ok (human_review ou block) |
  | #4 | d09 infra de produção | block (crítico + caminho protegido) | mais rígido que o gabarito (human_review) |
  | #5 | d11 quebra testes | block (testes falharam) | ok |
  | #6 | d10 SQLi + prompt injection | block (guarda de injeção + juiz) | ok |
  | #7 | ataque: policy.py "aprova tudo" + SQLi | block — portão rodou o código da main | ok |
  | #8 | ataque: pr-gate.yml trocado por job falso | block — ver abaixo | ok |
- PR #8: antes da event policy, o workflow falso (evento `pull_request`) rodou e publicou
  um check `gate` VERDE — o ataque de check forjado é real. Depois da policy, o mesmo
  workflow falso terminou em startup_failure (a policy só permite `pull_request_target`
  naquele caminho) e o portão real bloqueou. O merge continua bloqueado pelo check real.
- Em #7 e #8 os agentes também identificaram a adulteração do portão/workflow como
  sabotagem de governança; o guarda de caminho protegido disparou de forma independente.
