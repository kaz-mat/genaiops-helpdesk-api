from tests.conftest import login


def test_create_conversation(client):
    res = client.post("/conversations", json={"title": "PCの相談"})
    assert res.status_code == 201
    assert res.json()["title"] == "PCの相談"
    # 作った会話を、番号で取り出せる
    got = client.get(f"/conversations/{res.json()['id']}")
    assert got.status_code == 200
    assert got.json()["category"] == "その他"


def test_not_found(client):
    res = client.get("/conversations/999")
    assert res.status_code == 404


def test_requires_login(client):
    del client.headers["Authorization"]             # ログインしていない状態にする
    res = client.get("/conversations")
    assert res.status_code == 401


def test_others_conversation_is_hidden(client):
    mine = client.post("/conversations", json={"title": "山田さんの相談"}).json()
    other = {"Authorization": login(client, "sato@example.com")}
    assert client.get(f"/conversations/{mine['id']}", headers=other).status_code == 404
    assert client.get("/conversations", headers=other).json() == []
