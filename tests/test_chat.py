from app import config


def test_chat_saves_history(client, fake_llm):
    res = client.post("/chat", json={"message": "パスワードを忘れました"})
    assert res.status_code == 200
    assert res.json()["answer"] == "テスト用の回答です"
    conversation_id = res.json()["conversation_id"]
    messages = client.get(f"/conversations/{conversation_id}/messages").json()
    assert [m["role"] for m in messages] == ["user", "assistant"]


def test_rate_limit(client, fake_llm, monkeypatch):
    monkeypatch.setattr(config, "RATE_PER_MINUTE", 2)
    for _ in range(2):
        assert client.post("/chat", json={"message": "こんにちは"}).status_code == 200
    res = client.post("/chat", json={"message": "こんにちは"})
    assert res.status_code == 429
    assert fake_llm.calls == 2                      # 上限を超えたときは、AI を呼んでいない


def test_llm_error(client, fake_llm):
    fake_llm.fail = True
    res = client.post("/chat", json={"message": "こんにちは"})
    assert res.status_code == 503
    assert client.get("/conversations").json()[0]["title"] == "こんにちは"
    conversation_id = client.get("/conversations").json()[0]["id"]
    assert client.get(f"/conversations/{conversation_id}/messages").json() == []   # 失敗したら保存しない
