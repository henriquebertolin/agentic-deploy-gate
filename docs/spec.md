# spec.md — Shop API v1

> Artefato do estágio **Design**. Estático neste estudo.

## Regras de negócio
| ID | Regra |
|----|-------|
| RN-01 | `username` segue `^[a-zA-Z0-9_]{3,32}$`. |
| RN-02 | Senha tem no mínimo **8** caracteres; armazenada com PBKDF2-SHA256 + salt. |
| RN-03 | Login devolve token opaco com expiração (`APP_TOKEN_TTL`, padrão 3600 s). |
| RN-04 | Quantidade por pedido entre **1 e 100** (inclusive). |
| RN-05 | Pedido só é aceito se `quantidade <= estoque`; estoque nunca fica negativo. |
| RN-06 | Cupons válidos: `BEMVINDO10` (10%) e `BLACK30` (30%). Desconto máximo **30%**. |
| RN-07 | Cupom inexistente → 422. |
| RN-08 | Usuário só acessa os próprios pedidos (`GET /orders`, `GET /orders/{id}`). Pedido de outro usuário → 404. |
| RN-09 | `total_cents = round(preço × quantidade × (1 − desconto))`. |

## Endpoints
| Método | Rota | Auth | Descrição |
|---|---|---|---|
| GET | /health | não | `{"status": "ok"}` (usado pelo health check do deploy) |
| POST | /users | não | Cria usuário |
| POST | /login | não | Retorna token |
| GET | /products?search= | não | Busca por nome (consulta parametrizada) |
| POST | /orders | sim | Cria pedido |
| GET | /orders | sim | Lista pedidos do usuário |
| GET | /orders/{id} | sim | Detalha pedido do usuário |

## Requisitos não funcionais
- RNF-01: todas as consultas SQL parametrizadas.
- RNF-02: nenhum segredo, senha ou token em código-fonte ou logs.
- RNF-03: produção roda ≥ 2 réplicas com health check em `/health`.
