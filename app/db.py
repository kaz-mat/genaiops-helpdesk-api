"""データベースの準備（エンジンとセッション）"""
from sqlmodel import Session, create_engine

from app import config

DATABASE_URL = config.DATABASE_URL     # .env の値も使えるよう、config から読む

# SQLite は複数のスレッドから使えるように、PostgreSQL は最長5秒でつなぐのを諦める（DB が止まっても API が返らなくならないように）
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {"connect_timeout": 5}

# pool_pre_ping: 接続プールから取り出すたびに、接続が生きているかを確かめる
# （データベースの再起動や、Neon の自動停止のあとでも、切れた接続を使わない）
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)

# テーブルは Alembic のマイグレーションで作る（uv run alembic upgrade head）


def get_session():
    with Session(engine) as session:
        yield session
