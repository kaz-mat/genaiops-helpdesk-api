"""取り込み（ワーカーが動かす）: 文字を取り出す → チャンクに分ける → 埋め込み → 保存"""
import asyncio
from itertools import batched

from sqlmodel import Session

from app import db
from app.models import Document
from app.rag.chunker import extract_text, split_into_chunks
from app.rag.store import replace_chunks, set_status


async def ingest(doc_id: int, llm) -> int | None:
    with Session(db.engine) as session:
        doc = session.get(Document, doc_id)
        if doc is None:                                   # 取り込みの前に削除された
            return None
        filename, data = doc.filename, doc.content
    chunks = split_into_chunks(extract_text(filename, data))
    if not chunks:
        raise ValueError("資料から文字を取り出せませんでした")
    vectors: list[list[float]] = []
    for batch in batched(chunks, 20):                     # 20件ずつまとめて送る
        vectors += await llm.embed(list(batch), kind="document")
        await asyncio.sleep(1)                            # 1分あたりの上限を超えないよう、少し間を空ける
    # 前の断片を消してから書く（同じジョブが2回動いても、断片が二重にならない＝冪等）
    replace_chunks(doc_id, chunks, vectors)
    set_status(doc_id, "ready", chunk_count=len(chunks))
    return len(chunks)
