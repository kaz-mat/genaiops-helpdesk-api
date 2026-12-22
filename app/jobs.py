"""ジョブキュー（Procrastinate）: 時間のかかる処理をジョブとして PostgreSQL に入れ、ワーカーが取り出して動かす
ワーカーの起動: uv run python -m procrastinate --app=app.worker.qapp worker --queues=ingest
"""
import procrastinate
from procrastinate import JobContext, RetryStrategy

import structlog

from app import config
from app.llm.base import LLMError
from app.llm.factory import get_llm
from app.rag.ingest import ingest
from app.rag.store import set_status
from app.retry import RETRY_STATUS
from app.telemetry import trace_from, tracer

log = structlog.get_logger("app.jobs")

# Procrastinate は psycopg で直接つなぐので、SQLAlchemy 用の「+psycopg」を外した接続文字列を渡す
qapp = procrastinate.App(
    connector=procrastinate.PsycopgConnector(conninfo=config.DATABASE_URL.replace("+psycopg", "")))


class TemporaryError(Exception):
    """待てば直るかもしれない失敗（このときだけ、ジョブを再試行する）"""


# 再試行: TemporaryError のときだけ、5秒おいて、最大3回までやり直す（最初の1回と合わせて4回）
RETRY = RetryStrategy(max_attempts=3, wait=5, retry_exceptions={TemporaryError})


def is_temporary(e: Exception) -> bool:
    """AI のサービスの 429・500・503 は待てば直ることが多い。キーの間違い・読めない資料などは、何度やっても直らない"""
    return isinstance(e, LLMError) and e.status in RETRY_STATUS


@qapp.task(name="ingest_document", queue="ingest", retry=RETRY, pass_context=True)
async def ingest_document(context: JobContext, document_id: int, trace: dict | None = None):
    """資料の取り込み（ワーカーが動かす）。引数は JSON にできる値だけ（資料の番号と、トレースのしるし）"""
    # API から受け取ったしるしで、アップロードと同じトレースの続きとして span を作る
    with tracer.start_as_current_span("ingest_document", context=trace_from(trace)) as span:
        span.set_attribute("document.id", document_id)
        span.set_attribute("job.attempts", context.job.attempts)
        try:
            chunk_count = await ingest(document_id, get_llm())
            log.info("取り込みが終わりました", document_id=document_id, chunks=chunk_count)
        except Exception as e:
            span.record_exception(e)               # 捕まえた例外は、自分で span に残す
            if is_temporary(e) and context.job.attempts < RETRY.max_attempts:
                log.warning("取り込みを再試行します", document_id=document_id, error=str(e))
                set_status(document_id, "processing", error=f"再試行します: {e}"[:500])
                raise TemporaryError(str(e)) from e    # Procrastinate が、時間をおいてジョブを再試行する
            log.error("取り込みに失敗しました", document_id=document_id, error=str(e))
            set_status(document_id, "failed", error=str(e)[:500])
            raise                                      # 再試行しない（ジョブは failed になる）
