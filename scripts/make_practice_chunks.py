"""練習用の断片を増やす（検索の速さとインデックスを試すため。AI は呼ばないので費用なし）
使い方: uv run python scripts/make_practice_chunks.py          … 作る
        uv run python scripts/make_practice_chunks.py --delete … 片付ける（練習用の資料と断片を消す）
・「練習用の資料 1〜20」を作り、それぞれに 1,000 件の断片（でたらめな埋め込み）を入れる（合わせて 20,000 件）
・本物の質問の埋め込みとは似ていないので、/ask の答えには出てこない
"""
import sys
from pathlib import Path

import numpy as np
from sqlalchemy import delete, insert, text
from sqlmodel import Session, select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # helpdesk-api の app を読み込めるように
from app.db import engine
from app.models import Chunk, Document, User

DOCS, PER_DOC, DIM = 20, 1000, 768
rng = np.random.default_rng(0)                       # 毎回同じ値になるよう、乱数の種を決める
centers = rng.normal(size=(50, DIM))                 # 50 個の話題の中心（本物の資料のように、似た断片がかたまる）


def tidy():
    """消した行の片付けと、行の数などの統計の取り直し（実行計画を正しく選ばせる）"""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as con:
        con.execute(text("VACUUM ANALYZE chunk"))
        con.execute(text("VACUUM ANALYZE document"))


if "--delete" in sys.argv:
    with Session(engine) as session:
        ids = session.exec(select(Document.id).where(Document.filename.startswith("練習用の資料"))).all()
        session.exec(delete(Chunk).where(Chunk.document_id.in_(ids)))
        session.exec(delete(Document).where(Document.id.in_(ids)))
        session.commit()
    tidy()
    print(f"練習用の資料を {len(ids)} 件消しました")
    raise SystemExit(0)                             # 正常に終わった（終了コード 0）

with Session(engine) as session:
    if session.exec(select(Document).where(Document.filename.startswith("練習用の資料"))).first():
        raise SystemExit("練習用の資料はもうあります（作り直すときは、先に --delete で消す）")
    user = session.exec(select(User).order_by(User.id)).first()
    if user is None:
        raise SystemExit("ユーザーがいません。先に /docs で登録してください")
    for d in range(1, DOCS + 1):
        doc = Document(user_id=user.id, filename=f"練習用の資料 {d}", status="ready", chunk_count=PER_DOC)
        session.add(doc)
        session.flush()                              # 番号（doc.id）を先に決める
        topics = rng.integers(0, len(centers), PER_DOC)
        vectors = centers[topics] + rng.normal(scale=0.6, size=(PER_DOC, DIM))
        session.execute(insert(Chunk), [
            {"document_id": doc.id, "idx": i, "text": f"練習用の断片 {d}-{i}", "embedding": v.tolist()}
            for i, v in enumerate(vectors)])
        print(f"練習用の資料 {d}（番号 {doc.id}）: {PER_DOC}件")
    session.commit()
tidy()
print("できました")
