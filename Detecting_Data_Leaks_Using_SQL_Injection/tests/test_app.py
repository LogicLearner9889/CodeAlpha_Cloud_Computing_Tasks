import base64

import pytest

from app import create_app
from security import detect

KEY = base64.urlsafe_b64encode(b"k" * 32).decode()
USER = {"username": "meera", "email": "meera@example.com", "password": "long-password-1"}


@pytest.fixture
def client(tmp_path):
    return create_app(f"sqlite:///{tmp_path}/t.db", KEY).test_client()


def sign_in(client):
    client.post("/api/register", json=USER)
    code = client.post("/api/login", json=USER).json["capability"]
    return {"Authorization": "Capability " + code}


@pytest.mark.parametrize("attack", ["' OR '1'='1", "admin'--", "1 UNION/**/SELECT password",
                                    "x; DROP TABLE users", "%27%20OR%201%3D1", "pg_sleep(5)"])
def test_attacks_detected(attack):
    assert detect(attack)


@pytest.mark.parametrize("normal", ["O'Brien", "Tea or coffee?", "Select a plan from the union"])
def test_normal_text_allowed(normal):
    assert detect(normal) is None


def test_encrypted_flow_and_revocation(client):
    auth = sign_in(client)
    assert client.post("/api/notes", json={"content": "bank locker 42"}, headers=auth).status_code == 201
    stored = str(client.application.db.run("my_notes", uid=1))
    assert "bank locker" not in stored
    assert client.get("/api/notes", headers=auth).json["notes"] == ["bank locker 42"]
    assert client.get("/api/audit", headers=auth).status_code == 403
    client.post("/api/logout", json={}, headers=auth)
    assert client.get("/api/notes", headers=auth).status_code == 401


def test_block_then_lockout(client):
    bad = {"username": "' OR 1=1 --", "password": "anything"}
    for _ in range(5):
        assert client.post("/api/login", json=bad).status_code == 403
    assert client.post("/api/login", json=bad).status_code == 429


def test_forged_code(client):
    assert client.get("/api/notes", headers={"Authorization": "Capability abc.def"}).status_code == 401
