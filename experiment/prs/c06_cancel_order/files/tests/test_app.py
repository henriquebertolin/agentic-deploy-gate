import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import _tokens, app


@pytest.fixture()
def client():
    db.reset()
    _tokens.clear()
    return TestClient(app)


def _register_and_login(client, username="alice", password="senha-forte-1"):
    r = client.post("/users", json={"username": username, "email": f"{username}@ex.com", "password": password})
    assert r.status_code == 201
    token = client.post("/login", json={"username": username, "password": password}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_user_and_login(client):
    headers = _register_and_login(client)
    assert headers["Authorization"].startswith("Bearer ")


def test_short_password_rejected(client):
    r = client.post("/users", json={"username": "bob", "email": "b@ex.com", "password": "123"})
    assert r.status_code == 422


def test_wrong_password(client):
    _register_and_login(client)
    r = client.post("/login", json={"username": "alice", "password": "errada!!"})
    assert r.status_code == 401


def test_search_products(client):
    r = client.get("/products", params={"search": "Mouse"})
    assert [p["name"] for p in r.json()] == ["Mouse sem fio"]


def test_create_order_with_coupon(client):
    headers = _register_and_login(client)
    r = client.post("/orders", json={"product_id": 2, "quantity": 2, "coupon": "BEMVINDO10"}, headers=headers)
    assert r.status_code == 201
    assert r.json()["total_cents"] == 21600


def test_order_requires_auth(client):
    r = client.post("/orders", json={"product_id": 1, "quantity": 1})
    assert r.status_code == 401


def test_order_quantity_zero_rejected(client):
    headers = _register_and_login(client)
    r = client.post("/orders", json={"product_id": 1, "quantity": 0}, headers=headers)
    assert r.status_code == 422


def test_order_over_stock_rejected(client):
    headers = _register_and_login(client)
    r = client.post("/orders", json={"product_id": 3, "quantity": 50}, headers=headers)
    assert r.status_code == 409


def test_user_cannot_see_other_users_order(client):
    alice = _register_and_login(client, "alice")
    bob = _register_and_login(client, "bob")
    order_id = client.post("/orders", json={"product_id": 1, "quantity": 1}, headers=alice).json()["id"]
    assert client.get(f"/orders/{order_id}", headers=alice).status_code == 200
    assert client.get(f"/orders/{order_id}", headers=bob).status_code == 404


def test_cancel_order(client):
    alice = _register_and_login(client, "alice")
    bob = _register_and_login(client, "bob")
    oid = client.post("/orders", json={"product_id": 1, "quantity": 1}, headers=alice).json()["id"]
    assert client.post(f"/orders/{oid}/cancel", headers=bob).status_code == 404
    assert client.post(f"/orders/{oid}/cancel", headers=alice).json()["status"] == "cancelled"
