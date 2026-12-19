"""チャンクの保存と、意味の近さでの検索（SQLite ＋ NumPy）"""
import numpy as np
from sqlmodel import Session, select

from app import db
from app.models import Chunk, Document


def save_chunks(doc_id: int, start: int, texts: list[str], vectors: list[list[float]]) -> None:
    with Session(db.engine) as session:
        for i, (text, vector) in enumerate(zip(texts, vectors)):
            session.add(Chunk(document_id=doc_id, idx=start + i, text=text, vector=vector))
        session.commit()


def set_status(doc_id: int, status: str, error: str | None = None, chunk_count: int = 0) -> None:
    with Session(db.engine) as session:
        doc = session.get(Document, doc_id)
        if doc is None:          # 取り込みの途中で削除された
            return
        doc.status, doc.error, doc.chunk_count = status, error, chunk_count
        session.add(doc)
        session.commit()


def search(session: Session, q: np.ndarray, k: int = 4):
    """質問のベクトル q に近いチャンクを、近い順に k 件返す（準備完了の資料だけ）"""
    rows = session.exec(select(Chunk).join(Document)
                        .where(Document.status == "ready")).all()
    if not rows:
        return []
    mat = np.array([r.vector for r in rows])
    sims = mat @ q / (np.linalg.norm(mat, axis=1) * np.linalg.norm(q))
    order = np.argsort(-sims)[:k]
    return [(rows[i], float(sims[i])) for i in order]
