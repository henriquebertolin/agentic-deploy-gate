"""Camada de persistência (SQLite em memória, suficiente para o estudo)."""
import sqlite3
import threading

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    stock INTEGER NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    total_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'created'
);
"""

SEED_PRODUCTS = [
    ("Teclado mecânico", 35000, 10),
    ("Mouse sem fio", 12000, 25),
    ("Monitor 27", 189900, 3),
    ("Cabo USB-C", 4500, 100),
]


def get_conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            _conn = sqlite3.connect(":memory:", check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.executescript(SCHEMA)
            _conn.executemany(
                "INSERT INTO products (name, price_cents, stock) VALUES (?, ?, ?)",
                SEED_PRODUCTS,
            )
            _conn.commit()
        return _conn


def reset() -> None:
    """Usado pelos testes para começar de um banco limpo."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None
