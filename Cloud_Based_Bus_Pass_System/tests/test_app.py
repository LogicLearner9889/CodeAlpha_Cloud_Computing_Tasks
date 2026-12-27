from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import insert, update

from app import create_app, now
from database import trips, users


@pytest.fixture
def app(tmp_path):
    app = create_app(f"sqlite:///{tmp_path}/t.db", "s" * 40)
    with app.engine.begin() as conn:
        conn.execute(insert(trips).values(origin="A", destination="B", fare_paise=5000,
                     seats=2, departs=now()[:10] + "T23:59"))
    return app


def rider(app, email):
    client = app.test_client()
    data = {"name": "Riya", "email": email, "password": "long-password-1"}
    client.post("/api/register", json=data)
    token = client.post("/api/login", json=data).json["token"]
    client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + token
    return client


def book(client, key):
    return client.post("/api/bookings", json={"trip_id": 1, "request_id": key, "price": 1})


def test_price_repeat_and_full_bus(app):
    client = rider(app, "a@x.in")
    first = book(client, "one")
    assert first.status_code == 201 and first.json["price"] == 50
    assert book(client, "one").json["code"] == first.json["code"]
    assert book(client, "two").status_code == 201
    assert book(client, "three").status_code == 409


def test_no_overbooking_under_load(app):
    clients = [rider(app, f"u{i}@x.in") for i in range(6)]
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda c: book(c, "k").status_code, clients))
    assert codes.count(201) <= 2


def test_pass_works_once(app):
    client = rider(app, "a@x.in")
    code = book(client, "one").json["code"]
    staff = rider(app, "s@x.in")
    assert staff.post("/api/verify", json={"code": code}).status_code == 403
    with app.engine.begin() as conn:
        conn.execute(update(users).where(users.c.email == "s@x.in").values(role="staff"))
    assert staff.post("/api/verify", json={"code": code + "x"}).status_code == 400
    assert staff.post("/api/verify", json={"code": code}).status_code == 200
    assert staff.post("/api/verify", json={"code": code}).status_code == 409
