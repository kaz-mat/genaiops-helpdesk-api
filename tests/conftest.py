"""テストの準備（pytest が自動で読み込む）: テスト用のデータベースと、偽物の LLM に差し替える"""
import os

os.environ.setdefault("JWT_SECRET", "test-only-secret-for-pytest-0123456789")   # テスト専用の値
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""      # テストではトレースを送らない（Phoenix が無くても警告を出さない）

import pytest
from fastapi.testclient import TestClient
from procrastinate.testing import InMemoryConnector
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db, jobs
from app.db import get_session
from app.llm.base import LLMError, Usage
from app.llm.factory import get_llm
from app.main import app


class FakeLLM:
    """本物の AI の代わりに、決まった答えを返す偽物（モック）。呼ばれた回数も数える"""
    model = "gemini-3.5-flash-lite"     # 料金表にある名前（費用の計算を確かめるため）

    def __init__(self):
        self.calls = 0
        self.last_usage = Usage()
        self.fail = False            # True にすると、AI のサービスのエラーをまねる

    async def generate(self, messages, system):
        self.calls += 1
        if self.fail:
            raise LLMError("AI のサービスが混み合っています", 503)
        self.last_usage = Usage(input_tokens=100, output_tokens=20)
        return "テスト用の回答です"

    async def stream(self, messages, system):
        self.calls += 1
        self.last_usage = Usage(input_tokens=100, output_tokens=20)
        for piece in ["テスト用の", "回答です"]:
            yield piece

    async def embed(self, texts, kind="document"):
        return [[1.0] + [0.0] * 767 for _ in texts]


def login(client, email, password="password123") -> str:
    """ユーザーを登録してログインし、Authorization ヘッダーの値を返す"""
    client.post("/auth/register", json={"email": email, "password": password})
    res = client.post("/auth/login", data={"username": email, "password": password})
    return f"Bearer {res.json()['access_token']}"


@pytest.fixture
def fake_llm():
    return FakeLLM()


@pytest.fixture
def client(fake_llm, monkeypatch):
    # ① テストのたびに、メモリの中の空のデータベースを作る
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)   # engine を直接使う処理（ストリーミングなど）も差し替える

    def get_test_session():
        with Session(engine) as session:
            yield session

    # ② Depends で受け取っているものを、テストのときだけ差し替える
    app.dependency_overrides[get_session] = get_test_session
    app.dependency_overrides[get_llm] = lambda: fake_llm
    monkeypatch.setattr(jobs, "get_llm", lambda: fake_llm)   # ワーカーが使う LLM も偽物に
    # ③ ジョブキューは、メモリの中だけで動く偽物に替える（PostgreSQL につながない）
    with jobs.qapp.replace_connector(InMemoryConnector()):
        with jobs.qapp.open():
            client = TestClient(app)
            client.headers["Authorization"] = login(client, "yamada@example.com")   # ログインした状態で始める
            yield client
    app.dependency_overrides.clear()
