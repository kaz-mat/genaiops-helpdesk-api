def test_hello(client):
    res = client.get("/hello")
    assert res.status_code == 200
    assert res.json() == {"message": "こんにちは"}


def test_health(client):
    res = client.get("/health")
    assert res.json() == {"status": "ok"}
