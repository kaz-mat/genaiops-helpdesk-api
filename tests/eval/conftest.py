"""評価の回帰テストの準備: 本物の Gemini と、テスト専用の PostgreSQL を使う
・GEMINI_API_KEY か TEST_DATABASE_URL が無いときは、このフォルダのテストを飛ばす（skip）
・TEST_DATABASE_URL のデータベースは、テストのたびに作り直す（ふだんのデータベースを指定しない）
"""
import asyncio
import os

import pytest
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.llm.factory import get_llm
from evaluation.docs import load_docs


def pytest_collection_modifyitems(items):
    for item in items:
        if "tests/eval" in str(item.fspath).replace("\\", "/"):
            item.add_marker(pytest.mark.eval)          # uv run pytest -m eval で、評価のテストだけを選べる


@pytest.fixture(scope="session")
def eval_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not os.environ.get("GEMINI_API_KEY") or not url:
        pytest.skip("GEMINI_API_KEY と TEST_DATABASE_URL が無いので、評価のテストを飛ばします")
    engine = create_engine(url)
    with engine.begin() as con:
        con.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    SQLModel.metadata.drop_all(engine)                 # テスト専用のデータベースなので、作り直す
    SQLModel.metadata.create_all(engine)
    original, db.engine = db.engine, engine            # 取り込み・検索が使うエンジンを差し替える
    asyncio.run(load_docs(get_llm()))
    yield engine
    db.engine = original


@pytest.fixture
def session(eval_engine):
    with Session(eval_engine) as session:
        yield session


@pytest.fixture
def llm():
    return get_llm()       # テストごとに作る（asyncio.run のたびに、つなぎ直す必要があるため）
