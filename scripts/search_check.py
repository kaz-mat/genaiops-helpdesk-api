"""検索の確かめ（実行計画・正確な検索との比べ・絞り込み）
使い方: uv run python scripts/search_check.py
・先に scripts/make_practice_chunks.py で練習用の断片を入れておく
"""
import sys
from pathlib import Path

import numpy as np
from sqlalchemy import text
from sqlmodel import Session, select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # helpdesk-api の app を読み込めるように
from app.db import engine
from app.models import Chunk, Document
from app.rag.store import search

K = 10
with Session(engine) as session:
    doc = session.exec(select(Document).where(Document.filename == "練習用の資料 1")).first()
    if doc is None:
        raise SystemExit("練習用の資料がありません。先に scripts/make_practice_chunks.py を実行してください")
    base = session.exec(select(Chunk.embedding).where(Chunk.document_id == doc.id).limit(1)).one()
    q = np.array(base) + np.random.default_rng(1).normal(scale=0.3, size=len(base))   # 質問のつもりのベクトル

    print("■ 1. 実行計画（EXPLAIN ANALYZE）")
    plan = session.execute(text("EXPLAIN ANALYZE SELECT id FROM chunk ORDER BY embedding <=> CAST(:q AS vector) LIMIT 10"),
                           {"q": str(q.tolist())}).scalars().all()
    for line in plan:
        if "Scan" in line or "Execution Time" in line:
            print("   ", line.strip())

    print(f"■ 2. アプリの検索（上位 {K} 件）と、正確な検索（全件と比べる）の比べ")
    found = [c.id for c, _ in search(session, q, k=K)]
    session.execute(text("SET LOCAL enable_indexscan = off"))         # インデックスを使わせない＝全件と比べる
    exact = [c.id for c, _ in search(session, q, k=K)]
    session.rollback()                                                # SET LOCAL を元に戻す
    print(f"    同じだった件数: {len(set(found) & set(exact))} / {K}")

    print(f"■ 3. 資料を1つ（{doc.filename}）に絞って、上位 {K} 件を頼む（HNSW のインデックスを使わせる）")
    other = session.exec(select(Chunk.embedding).join(Document)
                         .where(Document.filename == "練習用の資料 2").limit(1)).one()  # ほかの資料に近い質問
    session.execute(text("SET LOCAL enable_sort = off"))             # 並べ替えを使わせない＝インデックスで近い順に取らせる
    hits = search(session, other, k=K, document_id=doc.id)
    session.rollback()
    print(f"    返ってきた件数: {len(hits)} 件")
