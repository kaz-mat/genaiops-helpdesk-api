import pytest

from app import config
from app.costs import cost_usd
from app.llm.base import Usage


def test_cost_counts_each_kind_once():
    # 送る 1,000（うちキャッシュ 400）・答え 100・考える 50
    usage = Usage(input_tokens=1000, output_tokens=100, thinking_tokens=50, cached_tokens=400)
    expected = (600 * 0.30 + 400 * 0.03 + 150 * 2.50) / 1_000_000
    assert cost_usd("gemini-3.5-flash-lite", usage) == pytest.approx(expected)


def test_unknown_model_costs_zero():
    assert cost_usd("unknown-model", Usage(input_tokens=1000)) == 0.0


def test_daily_costs(client):
    client.post("/chat", json={"message": "こんにちは"})
    rows = client.get("/usage/daily", params={"days": 1}).json()
    assert rows[0]["email"] == "yamada@example.com"
    assert rows[0]["requests"] == 1
    assert rows[0]["cost_usd"] == pytest.approx((100 * 0.30 + 20 * 2.50) / 1_000_000, abs=1e-6)


def test_cost_limit(client, monkeypatch):
    monkeypatch.setattr(config, "DAILY_COST_LIMIT_USD", 0.00001)    # 1回で超える小さい上限
    assert client.post("/chat", json={"message": "こんにちは"}).status_code == 200
    res = client.post("/chat", json={"message": "こんにちは"})
    assert res.status_code == 429
    assert "費用" in res.json()["detail"]
