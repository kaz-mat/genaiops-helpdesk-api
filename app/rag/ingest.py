"""取り込み（裏で動かす）: 文字を取り出す → チャンクに分ける → 埋め込み → 保存"""
import asyncio
from itertools import batched

from app.rag.chunker import extract_text, split_into_chunks
from app.rag.store import save_chunks, set_status


async def ingest(doc_id: int, filename: str, data: bytes, llm) -> None:
    try:
        chunks = split_into_chunks(extract_text(filename, data))
        if not chunks:
            raise ValueError("資料から文字を取り出せませんでした")
        done = 0
        for batch in batched(chunks, 20):                 # 20件ずつまとめて送る
            vectors = await llm.embed(list(batch), kind="document")
            save_chunks(doc_id, done, list(batch), vectors)
            done += len(batch)
            await asyncio.sleep(1)                        # 1分あたりの上限を超えないよう、少し間を空ける
        set_status(doc_id, "ready", chunk_count=done)
    except Exception as e:
        # 裏で動く処理の失敗は利用者に見えないので、状態として残す
        set_status(doc_id, "failed", error=str(e)[:500])
