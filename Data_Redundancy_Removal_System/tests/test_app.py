import pytest
from app import create_app

A = {"name": "Asha Roy", "email": "asha@example.com", "phone": "+91 98765 43210"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    return create_app(f"sqlite:///{tmp_path}/t.db").test_client()


def add(client, **changes):
    return client.post("/api/records", json={**A, **changes})


def test_unique_then_redundant(client):
    assert add(client).status_code == 201
    assert add(client, email=" ASHA@example.com ").status_code == 409
    assert add(client, email="b@example.com", phone="9876543210").status_code == 409


def test_false_positive_review(client):
    add(client)
    assert add(client, name="Rahul Das", email="r@example.com").status_code == 202
    item = client.get("/api/overview").json["reviews"][0]
    result = client.post(f"/api/reviews/{item['id']}", json={"approve": True})
    assert result.json["status"] == "false_positive"
    assert len(client.get("/api/overview").json["records"]) == 2


def test_errors(client):
    assert add(client, email="bad").status_code == 400
    assert add(client, phone=12345).status_code == 400
    assert client.post("/api/records", data="x").status_code == 400
    assert client.post("/api/reviews/99", json={"approve": True}).status_code == 404


def test_csv(client):
    text = "name,email,phone\nAsha Roy,a@x.in,9876543210\nAsha Roy,a@x.in,9876543210\nBad,no,1\n"
    out = client.post("/api/import", json={"csv": text}).json
    assert (out["unique"], out["redundant"], len(out["errors"])) == (1, 1, 1)
