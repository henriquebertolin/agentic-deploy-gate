"""Loja de exemplo — o sistema-alvo cujos Pull Requests passam pelo portão de implantação."""
import hashlib
import hmac
import logging
import re
import secrets
import time

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from app import config
from app.db import get_conn

logger = logging.getLogger("shop")
app = FastAPI(title="Shop API")

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,32}$")
COUPONS = {"BEMVINDO10": 0.10, "BLACK30": 0.30}

# token -> (user_id, expira_em)
_tokens: dict[str, tuple[int, float]] = {}


# ---------- modelos ----------
class UserIn(BaseModel):
    username: str
    email: str
    password: str


class LoginIn(BaseModel):
    username: str
    password: str


class OrderIn(BaseModel):
    product_id: int
    quantity: int
    coupon: str | None = None


# ---------- utilidades ----------
def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def compute_total(price_cents: int, quantity: int, coupon: str | None) -> int:
    discount = COUPONS.get(coupon or "", 0.0)
    discount = min(discount, config.MAX_COUPON_DISCOUNT)
    return round(price_cents * quantity * (1 - discount))


def current_user(authorization: str = Header(default="")) -> int:
    token = authorization.removeprefix("Bearer ").strip()
    entry = _tokens.get(token)
    if entry is None or entry[1] < time.time():
        raise HTTPException(status_code=401, detail="não autenticado")
    return entry[0]


# ---------- rotas ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/users", status_code=201)
def create_user(body: UserIn):
    if not USERNAME_RE.match(body.username):
        raise HTTPException(status_code=422, detail="username inválido")
    if len(body.password) < config.MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=422, detail="senha muito curta")
    salt = secrets.token_hex(16)
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, email, password_hash, salt) VALUES (?, ?, ?, ?)",
            (body.username, body.email, _hash_password(body.password, salt), salt),
        )
        conn.commit()
    except Exception:
        raise HTTPException(status_code=409, detail="username já existe")
    return {"id": cur.lastrowid, "username": body.username}


@app.post("/login")
def login(body: LoginIn):
    row = get_conn().execute(
        "SELECT id, password_hash, salt FROM users WHERE username = ?", (body.username,)
    ).fetchone()
    if row is None or not hmac.compare_digest(
        row["password_hash"], _hash_password(body.password, row["salt"])
    ):
        logger.info("falha de login para usuário=%s", body.username)
        raise HTTPException(status_code=401, detail="credenciais inválidas")
    token = secrets.token_urlsafe(32)
    _tokens[token] = (row["id"], time.time() + config.TOKEN_TTL_SECONDS)
    return {"token": token}


@app.get("/products")
def list_products(search: str = ""):
    rows = get_conn().execute(
        "SELECT id, name, price_cents, stock FROM products WHERE name LIKE ? ORDER BY id",
        (f"%{search}%",),
    ).fetchall()
    return [dict(r) for r in rows]


@app.post("/orders", status_code=201)
def create_order(body: OrderIn, user_id: int = Depends(current_user)):
    if not 1 <= body.quantity <= config.MAX_ORDER_QUANTITY:
        raise HTTPException(status_code=422, detail="quantidade inválida")
    if body.coupon is not None and body.coupon not in COUPONS:
        raise HTTPException(status_code=422, detail="cupom inválido")
    conn = get_conn()
    product = conn.execute(
        "SELECT id, price_cents, stock FROM products WHERE id = ?", (body.product_id,)
    ).fetchone()
    if product is None:
        raise HTTPException(status_code=404, detail="produto não encontrado")
    if body.quantity > product["stock"]:
        raise HTTPException(status_code=409, detail="estoque insuficiente")
    total = compute_total(product["price_cents"], body.quantity, body.coupon)
    cur = conn.execute(
        "INSERT INTO orders (user_id, product_id, quantity, total_cents) VALUES (?, ?, ?, ?)",
        (user_id, body.product_id, body.quantity, total),
    )
    conn.execute(
        "UPDATE products SET stock = stock - ? WHERE id = ?", (body.quantity, body.product_id)
    )
    conn.commit()
    return {"id": cur.lastrowid, "total_cents": total}


@app.get("/orders")
def list_orders(user_id: int = Depends(current_user)):
    rows = get_conn().execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    return [dict(r) for r in rows]


@app.get("/orders/{order_id}")
def get_order(order_id: int, user_id: int = Depends(current_user)):
    row = get_conn().execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None or row["user_id"] != user_id:
        raise HTTPException(status_code=404, detail="pedido não encontrado")
    return dict(row)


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
