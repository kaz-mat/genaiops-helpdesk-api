import asyncio

from sqlmodel import Session, func, select

from app import db, jobs
from app.llm.base import LLMError
from app.models import Chunk
from app.rag.ingest import ingest

MD = "# 休暇\n\n有給休暇は、入社して半年たつと10日もらえます。\n\n# 経費\n\n交通費は月末にまとめて申請します。\n".encode()


def run_jobs():
    """たまっているジョブを、ワーカーで1回ずつ動かす（テスト用）"""
    jobs.qapp.run_worker(wait=False, queues=["ingest"])


def chunk_count(document_id: int) -> int:
    with Session(db.engine) as session:
        return session.exec(select(func.count()).select_from(Chunk)
                            .where(Chunk.document_id == document_id)).one()


def test_upload_defers_job(client):
    res = client.post("/documents", files={"file": ("規程.md", MD)})
    assert res.status_code == 202
    doc_id = res.json()["id"]
    assert res.json()["status"] == "processing"          # ワーカーが動くまでは処理中のまま
    assert client.get(f"/documents/{doc_id}").json()["status"] == "processing"
    run_jobs()
    doc = client.get(f"/documents/{doc_id}").json()
    assert doc["status"] == "ready"
    assert doc["chunk_count"] == chunk_count(doc_id) > 0


def test_ingest_twice_is_idempotent(client, fake_llm):
    doc_id = client.post("/documents", files={"file": ("規程.md", MD)}).json()["id"]
    run_jobs()
    first = chunk_count(doc_id)
    asyncio.run(ingest(doc_id, fake_llm))                # 同じ資料の取り込みを、もう一度動かす
    assert chunk_count(doc_id) == first                  # 断片が二重にならない


def test_retry_then_failed(client, fake_llm, monkeypatch):
    calls = []

    async def broken_embed(texts, kind="document"):
        calls.append(1)
        raise LLMError("AI のサービスが混み合っています", 503)
    monkeypatch.setattr(fake_llm, "embed", broken_embed)
    monkeypatch.setattr(jobs.RETRY, "wait", 0)           # テストでは待たない
    doc_id = client.post("/documents", files={"file": ("規程.md", MD)}).json()["id"]
    run_jobs()
    doc = client.get(f"/documents/{doc_id}").json()
    assert doc["status"] == "failed"
    assert "混み合って" in doc["error_message"]
    assert len(calls) == 4                               # 最初の1回＋再試行3回


def test_no_retry_for_bad_key(client, fake_llm, monkeypatch):
    calls = []

    async def bad_key(texts, kind="document"):
        calls.append(1)
        raise LLMError("API キーが正しくありません", 401)
    monkeypatch.setattr(fake_llm, "embed", bad_key)
    doc_id = client.post("/documents", files={"file": ("規程.md", MD)}).json()["id"]
    run_jobs()
    assert client.get(f"/documents/{doc_id}").json()["status"] == "failed"
    assert len(calls) == 1                               # 待っても直らないので、やり直さない
