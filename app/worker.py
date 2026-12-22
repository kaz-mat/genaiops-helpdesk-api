"""ワーカーの入り口（ログとトレースの準備をしてから、ジョブの定義を読み込む）
起動: uv run python -m procrastinate --app=app.worker.qapp worker --queues=ingest
"""
from app import config  # noqa: F401  .env を先に読む
from app.logs import setup_logging
from app.telemetry import setup_tracing

setup_logging()
setup_tracing("helpdesk-worker")

from app.jobs import qapp  # noqa: E402,F401
