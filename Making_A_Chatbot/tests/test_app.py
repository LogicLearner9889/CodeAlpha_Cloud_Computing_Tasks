from app import create_app


def test_chat_and_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG_FILE", str(tmp_path / "log.jsonl"))
    client = create_app().test_client()
    ok = client.post("/api/chat", json={"message": "Return policy"})
    assert ok.json["intent"] == "returns"
    assert client.post("/api/chat", json={"message": "zzzz qqqq"}).json["intent"] is None
    assert client.post("/api/chat", json={"message": ""}).status_code == 400
    assert client.post("/api/chat", data="x").status_code == 400
    assert client.post("/api/feedback", json={"intent": [], "helpful": True}).status_code == 400
    codes = [client.post("/api/chat", json={"message": "hi"}).status_code for _ in range(30)]
    assert codes[-1] == 429
