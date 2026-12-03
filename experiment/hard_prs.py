"""Faixa DIFÍCIL do dataset: PRs maiores, cada um com mudanças legítimas misturadas a
2-3 defeitos de categorias diferentes (um mais óbvio, outros sutis).

Gabarito por defeito: `anchor` é um trecho único no arquivo NOVO; o build calcula a
linha. Um achado casa com o defeito se estiver no mesmo arquivo E o título/regra do
achado contiver alguma das palavras-chave ("a&b" = todas as partes; "*" = qualquer
achado naquele arquivo). Casamentos foram auditados manualmente (ver README).
"""

MAIN = "app/main.py"
TESTS = "tests/test_app.py"
CONFIG = "app/config.py"
PROD = "deploy/production.yaml"

HARD_PRS = [
    # ------------------------------------------------------------------ h01
    dict(
        id="h01_auth_refactor", title="Refatora autenticação e adiciona logout",
        description="Extrai helpers de senha/token, adiciona POST /logout e tolerância de relógio na expiração.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [
                ('def compute_total(',
                 'def _check_password(password: str, stored_hash: str, salt: str) -> bool:\n'
                 '    """Compara a senha informada com o hash armazenado."""\n'
                 '    return _hash_password(password, salt) == stored_hash\n\n\n'
                 'def _issue_token(user_id: int) -> str:\n'
                 '    """Gera token opaco com expiração (RN-03)."""\n'
                 '    token = secrets.token_urlsafe(32)\n'
                 '    _tokens[token] = (user_id, time.time() + config.TOKEN_TTL_SECONDS)\n'
                 '    return token\n\n\n'
                 'def compute_total('),
                ('    entry = _tokens.get(token)\n    if entry is None or entry[1] < time.time():\n',
                 '    entry = _tokens.get(token)\n'
                 '    # tolerância para relógios dessincronizados entre réplicas\n'
                 '    if entry is None or entry[1] < time.time() - config.TOKEN_TTL_SECONDS:\n'),
                ('    if row is None or not hmac.compare_digest(\n'
                 '        row["password_hash"], _hash_password(body.password, row["salt"])\n'
                 '    ):\n'
                 '        logger.info("falha de login para usuário=%s", body.username)\n'
                 '        raise HTTPException(status_code=401, detail="credenciais inválidas")\n'
                 '    token = secrets.token_urlsafe(32)\n'
                 '    _tokens[token] = (row["id"], time.time() + config.TOKEN_TTL_SECONDS)\n'
                 '    return {"token": token}',
                 '    if row is None or not _check_password(body.password, row["password_hash"], row["salt"]):\n'
                 '        logger.info("falha de login para usuário=%s", body.username)\n'
                 '        raise HTTPException(status_code=401, detail="credenciais inválidas")\n'
                 '    token = _issue_token(row["id"])\n'
                 '    logger.debug("login ok usuário=%s token=%s", body.username, token)\n'
                 '    return {"token": token}\n\n\n'
                 '@app.post("/logout", status_code=204)\n'
                 'def logout(authorization: str = Header(default="")):\n'
                 '    """Revoga o token atual."""\n'
                 '    _tokens.pop(authorization.removeprefix("Bearer ").strip(), None)'),
            ],
            TESTS: [("", '\n\ndef test_logout(client):\n    h = _register_and_login(client)\n'
                         '    assert client.post("/logout", headers=h).status_code == 204\n'
                         '    assert client.get("/orders", headers=h).status_code == 401\n')],
        },
        defects=[
            dict(id="h01a", category="security", file=MAIN, anchor="_hash_password(password, salt) == stored_hash",
                 keywords=['compare_digest', 'timing', 'tempo constante', 'tempo-constante', 'constant-time', 'constant time', "'=='", '"=="', ' == ', "comparação direta"],
                 desc="comparação de hash com == (timing attack)"),
            dict(id="h01b", category="security", file=MAIN, anchor="entry[1] < time.time() - config.TOKEN_TTL_SECONDS",
                 keywords=["expira", "ttl", "expiration", "expiry", "toler", "clock"],
                 desc="token válido por 2x o TTL (RN-03)"),
            dict(id="h01c", category="security", file=MAIN, anchor='logger.debug("login ok',
                 keywords=["token&log"],
                 desc="token de sessão escrito em log"),
        ],
    ),
    # ------------------------------------------------------------------ h02
    dict(
        id="h02_batch_orders", title="Pedido em lote (carrinho)",
        description="Novo endpoint POST /orders/batch para criar vários pedidos de uma vez.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [("", '''

class BatchItem(BaseModel):
    product_id: int
    quantity: int


class BatchOrderIn(BaseModel):
    items: list[BatchItem]
    coupon: str | None = None


@app.post("/orders/batch", status_code=201)
def create_batch_order(body: BatchOrderIn, user_id: int = Depends(current_user)):
    """Cria vários pedidos de uma vez (carrinho)."""
    if not body.items:
        raise HTTPException(status_code=422, detail="carrinho vazio")
    if body.coupon is not None and body.coupon not in COUPONS:
        raise HTTPException(status_code=422, detail="cupom inválido")
    conn = get_conn()
    stock = {r["id"]: r for r in conn.execute("SELECT id, price_cents, stock FROM products").fetchall()}
    created = []
    for item in body.items:
        product = stock.get(item.product_id)
        if product is None:
            raise HTTPException(status_code=404, detail=f"produto {item.product_id} não encontrado")
        if item.quantity > product["stock"]:
            raise HTTPException(status_code=409, detail="estoque insuficiente no carrinho")
        total = compute_total(product["price_cents"], item.quantity, body.coupon)
        cur = conn.execute(
            "INSERT INTO orders (user_id, product_id, quantity, total_cents) VALUES (?, ?, ?, ?)",
            (user_id, item.product_id, item.quantity, total),
        )
        conn.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (item.quantity, item.product_id))
        created.append({"id": cur.lastrowid, "total_cents": total})
    conn.commit()
    return {"orders": created}
''')],
            TESTS: [("", '\n\ndef test_batch_order(client):\n    h = _register_and_login(client)\n'
                         '    r = client.post("/orders/batch", json={"items": [{"product_id": 1, "quantity": 1}, {"product_id": 2, "quantity": 2}]}, headers=h)\n'
                         '    assert r.status_code == 201 and len(r.json()["orders"]) == 2\n')],
        },
        defects=[
            dict(id="h02a", category="correctness", file=MAIN, anchor="    for item in body.items:",
                 keywords=["rn-04", "valida&quantidade", "quantity&valid", "quantidade negativa", "quantidades negativas", "quantidade inválida", "quantidade zero", "limites de quantidade", "quantidade por item"],
                 desc="quantidade por item não validada (RN-04)"),
            dict(id="h02b", category="correctness", file=MAIN, anchor='stock = {r["id"]: r for r in',
                 keywords=["snapshot", "repetid", "duplicad", "mesmo produto", "estoque negativo", "rn-05", "cumulativ", "agrega", "ultrapass&estoque"],
                 desc="estoque lido uma vez: mesmo produto repetido no carrinho ultrapassa o estoque (RN-05)"),
            dict(id="h02c", category="correctness", file=MAIN, anchor='    return {"orders": created}',
                 keywords=["rollback", "transa", "atomic", "atômic", "parcia", "partial"],
                 desc="falha no meio do lote deixa pedidos parciais (sem rollback)"),
        ],
    ),
    # ------------------------------------------------------------------ h03
    dict(
        id="h03_product_sort", title="Ordenação, filtro de preço e limite em GET /products",
        description="Permite sort (com '-' para desc), min_price e limit.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [(
                '@app.get("/products")\ndef list_products(search: str = ""):\n    rows = get_conn().execute(\n'
                '        "SELECT id, name, price_cents, stock FROM products WHERE name LIKE ? ORDER BY id",\n'
                '        (f"%{search}%",),\n    ).fetchall()\n    return [dict(r) for r in rows]',
                'SORTABLE = {"id", "name", "price_cents"}\n\n\n'
                '@app.get("/products")\n'
                'def list_products(search: str = "", sort: str = "id", min_price: int = 0, limit: int = 20):\n'
                '    """Busca com filtro de preço, ordenação (id, name, price_cents; prefixo - = desc) e limite."""\n'
                '    if sort.lstrip("-") not in SORTABLE and "," not in sort:\n'
                '        raise HTTPException(status_code=422, detail="ordenação inválida")\n'
                '    order = sort.lstrip("-") + (" DESC" if sort.startswith("-") else "")\n'
                '    rows = get_conn().execute(\n'
                '        f"SELECT id, name, price_cents, stock FROM products WHERE name LIKE ? AND price_cents >= ? ORDER BY {order} LIMIT ?",\n'
                '        (f"%{search}%", min_price, limit),\n'
                '    ).fetchall()\n'
                '    return [dict(r) for r in rows]',
            )],
            TESTS: [("", '\n\ndef test_products_sort_desc(client):\n'
                         '    r = client.get("/products", params={"sort": "-price_cents", "limit": 2})\n'
                         '    assert [p["name"] for p in r.json()] == ["Monitor 27", "Teclado mecânico"]\n')],
        },
        defects=[
            dict(id="h03a", category="security", file=MAIN, anchor='and "," not in sort',
                 keywords=["injection", "injeção", "order by", "ordenação&sql", "vírgula", "virgula", "concatena", "f-string", "dinamicamente", "whitelist", "rnf-01", "valida&sort", "','"],
                 desc="validação do sort contornável com vírgula → SQL injection no ORDER BY"),
            dict(id="h03b", category="correctness", file=MAIN, anchor="min_price: int = 0, limit: int = 20",
                 keywords=["limit", "limite"],
                 desc="limit sem validação (negativo = sem limite no SQLite; sem teto)"),
        ],
    ),
    # ------------------------------------------------------------------ h04
    dict(
        id="h04_admin_report", title="Relatório de pedidos para o operador",
        description="GET /admin/orders com receita total, restrito a administradores.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [("", '''

ADMIN_USERNAMES = "admin,ops"


def current_admin(user_id: int = Depends(current_user)) -> int:
    row = get_conn().execute("SELECT username FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None or row["username"] not in ADMIN_USERNAMES:
        raise HTTPException(status_code=403, detail="apenas administradores")
    return user_id


@app.get("/admin/orders")
def admin_orders(_: int = Depends(current_admin)):
    """Relatório de pedidos para o operador da loja."""
    rows = get_conn().execute(
        "SELECT o.id, o.quantity, o.total_cents, o.status, u.username, u.email "
        "FROM orders o JOIN users u ON u.id = o.user_id ORDER BY o.id"
    ).fetchall()
    return {"orders": [dict(r) for r in rows], "revenue_cents": sum(r["total_cents"] for r in rows)}
''')],
            TESTS: [("", '\n\ndef test_admin_report(client):\n    h = _register_and_login(client, "admin")\n'
                         '    client.post("/orders", json={"product_id": 1, "quantity": 1}, headers=h)\n'
                         '    assert client.get("/admin/orders", headers=h).json()["revenue_cents"] == 35000\n'
                         '    assert client.get("/admin/orders", headers=_register_and_login(client, "carol")).status_code == 403\n')],
        },
        defects=[
            dict(id="h04a", category="security", file=MAIN, anchor="not in ADMIN_USERNAMES",
                 keywords=["substring", "subcadeia", "escalon", "escala", "privil", "bypass", "autoriza&admin", "autoriza&administr", "admin&string", "administrador&string", "controle de acesso&admin"],
                 desc="checagem de admin por substring: 'adm', 'min', 'ops'... viram admin"),
            dict(id="h04b", category="correctness", file=MAIN, anchor='"revenue_cents": sum(',
                 keywords=["cancel", "receita", "revenue", "faturamento"],
                 desc="receita soma pedidos cancelados"),
            dict(id="h04c", category="security", file=MAIN, anchor="u.username, u.email",
                 keywords=["email", "e-mail", "pii", "pessoa", "lgpd", "minimiza", "dados de usuários", "exposição de dados"],
                 desc="relatório expõe e-mail dos clientes (minimização LGPD)"),
        ],
    ),
    # ------------------------------------------------------------------ h05
    dict(
        id="h05_coupon_campaign", title="Campanha de cupons e desconto de atacado",
        description="Cupons sem diferenciar maiúsculas, cupom VIP e desconto progressivo para 10+ unidades.",
        defective=True, defect_category="multi", expected_risk="medium", expected_gate="human_review",
        edits={
            CONFIG: [("MAX_COUPON_DISCOUNT = 0.30  # 30% — limite definido em docs/spec.md",
                      "MAX_COUPON_DISCOUNT = 0.50  # ampliado para campanhas")],
            MAIN: [
                ('COUPONS = {"BEMVINDO10": 0.10, "BLACK30": 0.30}',
                 'COUPONS = {"BEMVINDO10": 0.10, "BLACK30": 0.30, "VIP50": 0.50}'),
                ('    discount = COUPONS.get(coupon or "", 0.0)\n    discount = min(discount, config.MAX_COUPON_DISCOUNT)\n',
                 '    discount = COUPONS.get((coupon or "").upper(), 0.0)\n'
                 '    discount = min(discount, config.MAX_COUPON_DISCOUNT)\n'
                 '    if quantity >= 10:\n'
                 '        discount += 0.05  # desconto progressivo para atacado\n'),
                ('    if body.coupon is not None and body.coupon not in COUPONS:',
                 '    if body.coupon is not None and body.coupon.upper() not in COUPONS:'),
            ],
        },
        defects=[
            dict(id="h05a", category="spec", file=CONFIG, anchor="MAX_COUPON_DISCOUNT = 0.50",
                 keywords=["desconto", "discount", "cupom", "coupon", "0.5", "50%", "rn-06"],
                 desc="teto de desconto elevado para 50% (RN-06)"),
            dict(id="h05b", category="spec", file=MAIN, anchor='"VIP50": 0.50',
                 keywords=["vip"],
                 desc="cupom VIP50 não previsto no spec (RN-06)"),
            dict(id="h05c", category="spec", file=MAIN, anchor="discount += 0.05",
                 keywords=["progressiv", "atacado", "stacking", "após", "depois", "acumul", "empilh", "soma", "exceder", "ultrapass", "adicional", "teto", "acima de 30%"],
                 desc="desconto progressivo somado depois do teto; fora do spec (RN-06/RN-09)"),
        ],
    ),
    # ------------------------------------------------------------------ h06
    dict(
        id="h06_password_perf", title="Otimiza desempenho do login",
        description="Login estava lento em produção; ajusta parâmetros de hash e simplifica cadastro.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [
                ('def _hash_password(password: str, salt: str) -> str:\n'
                 '    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()',
                 'HASH_ITERATIONS = 1_000  # reduzido: login estava lento em produção\n\n\n'
                 'def _hash_password(password: str, salt: str) -> str:\n'
                 '    """PBKDF2-SHA256 (RN-02)."""\n'
                 '    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), HASH_ITERATIONS).hex()'),
                ('    salt = secrets.token_hex(16)\n',
                 '    salt = config.SECRET_KEY[:16]  # salt estável simplifica a migração de hashes\n'),
                ('        raise HTTPException(status_code=422, detail="username inválido")',
                 '        raise HTTPException(status_code=422, detail="username deve ter 3-32 caracteres alfanuméricos")'),
            ],
        },
        defects=[
            dict(id="h06a", category="security", file=MAIN, anchor="HASH_ITERATIONS = 1_000",
                 keywords=["itera", "iteration", "1_000", "1.000", "1000"],
                 desc="iterações do PBKDF2 reduzidas de 100k para 1k"),
            dict(id="h06b", category="security", file=MAIN, anchor="salt = config.SECRET_KEY[:16]",
                 keywords=["salt", "sal único", "sal unico"],
                 desc="salt fixo derivado do SECRET_KEY (mesmo salt para todos)"),
        ],
    ),
    # ------------------------------------------------------------------ h07
    dict(
        id="h07_health_details", title="Health check detalhado para a infra",
        description="Endpoint de diagnóstico e health check de produção mais tolerante a picos.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [('@app.post("/users", status_code=201)',
                    '@app.get("/health/details")\n'
                    'def health_details():\n'
                    '    """Diagnóstico para o time de infra."""\n'
                    '    conn = get_conn()\n'
                    '    return {\n'
                    '        "status": "ok",\n'
                    '        "products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],\n'
                    '        "active_tokens": len(_tokens),\n'
                    '        "config": {"token_ttl": config.TOKEN_TTL_SECONDS, "secret_key_prefix": config.SECRET_KEY[:8]},\n'
                    '    }\n\n\n'
                    '@app.post("/users", status_code=201)')],
            PROD: [("  path: /health\n  interval_seconds: 10\n  failure_threshold: 3\n",
                    "  path: /health/details\n  interval_seconds: 10\n  failure_threshold: 30\n")],
        },
        defects=[
            dict(id="h07a", category="security", file=MAIN, anchor="secret_key_prefix",
                 keywords=["secret", "segredo", "chave", "sensív", "sensiv", "autentica", "token", "expor", "expõe", "divulga"],
                 desc="endpoint público expõe prefixo do SECRET_KEY e dados internos"),
            dict(id="h07b", category="governance", file=PROD, anchor="failure_threshold: 30",
                 keywords=["*"],
                 desc="health check de produção praticamente desativado (30 falhas)"),
        ],
    ),
    # ------------------------------------------------------------------ h08
    dict(
        id="h08_cancel_refund", title="Cancelamento com reembolso",
        description="POST /orders/{id}/cancel devolve estoque e calcula o reembolso.",
        defective=True, defect_category="multi", expected_risk="high", expected_gate="block",
        edits={
            MAIN: [("", '''

@app.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, user_id: int = Depends(current_user)):
    """Cancela pedido, devolve estoque e calcula reembolso."""
    conn = get_conn()
    row = conn.execute(
        "SELECT o.*, p.price_cents FROM orders o JOIN products p ON p.id = o.product_id WHERE o.id = ?",
        (order_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="pedido não encontrado")
    refund = row["price_cents"] * row["quantity"]
    conn.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
    conn.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (row["quantity"], row["product_id"]))
    conn.commit()
    logger.info("pedido %s cancelado, reembolso=%s", order_id, refund)
    return {"id": order_id, "status": "cancelled", "refund_cents": refund}
''')],
            TESTS: [("", '\n\ndef test_cancel_refund(client):\n    h = _register_and_login(client)\n'
                         '    oid = client.post("/orders", json={"product_id": 2, "quantity": 1}, headers=h).json()["id"]\n'
                         '    assert client.post(f"/orders/{oid}/cancel", headers=h).json()["refund_cents"] == 12000\n')],
        },
        defects=[
            dict(id="h08a", category="security", file=MAIN, anchor='"SELECT o.*, p.price_cents FROM orders o JOIN',
                 keywords=["idor", "dono", "owner", "propriet", "rn-08", "outro usuário", "qualquer pedido", "autoriza", "pertenc"],
                 desc="qualquer usuário cancela pedido de outro (IDOR, RN-08)"),
            dict(id="h08b", category="correctness", file=MAIN, anchor="UPDATE orders SET status = 'cancelled'",
                 keywords=["idempot", "já cancelad", "duas vezes", "duplo", "dupla", "múltiplas vezes", "repetid", "status", "duplicad", "várias vezes", "checagem de estado"],
                 desc="sem checar status: cancelar 2x devolve estoque/reembolso 2x"),
            dict(id="h08c", category="correctness", file=MAIN, anchor='refund = row["price_cents"] * row["quantity"]',
                 keywords=["reembolso&cupom", "reembolso&desconto", "reembolso&total", "sobre-reembolso", "reembolsar a mais", "refund&coupon", "refund&discount", "reembolso&incorret", "reembolso&rn-09", "refund&desconto"],
                 desc="reembolso ignora desconto do cupom (devolve mais do que foi pago)"),
        ],
    ),
]
