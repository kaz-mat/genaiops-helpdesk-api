"""チャンクの保存と、意味の近さでの検索（PostgreSQL ＋ pgvector）"""
from sqlalchemy import delete, text
from sqlmodel import Session, select

from app import db
from app.models import Chunk, Document
from app.telemetry import tracer


def replace_chunks(doc_id: int, texts: list[str], vectors: list[list[float]]) -> None:
    """資料の断片を入れ替える（古い断片を消して新しい断片を書く。1つのトランザクションで確定する）"""
    with Session(db.engine) as session:
        session.exec(delete(Chunk).where(Chunk.document_id == doc_id))
        for i, (text, vector) in enumerate(zip(texts, vectors)):
            session.add(Chunk(document_id=doc_id, idx=i, text=text, embedding=vector))
        session.commit()


def set_status(doc_id: int, status: str, error: str | None = None, chunk_count: int = 0) -> None:
    with Session(db.engine) as session:
        doc = session.get(Document, doc_id)
        if doc is None:          # 取り込みの途中で削除された
            return
        doc.status, doc.error_message, doc.chunk_count = status, error, chunk_count
        session.add(doc)
        session.commit()


def search(session: Session, q, k: int = 4, document_id: int | None = None):
    """質問のベクトル q に近いチャンクを、近い順に k 件返す（準備完了の資料だけ。document_id で1つの資料に絞れる）"""
    distance = Chunk.embedding.cosine_distance(q).label("distance")    # コサイン距離（0 に近いほど似ている）
    query = select(Chunk, distance).join(Document).where(Document.status == "ready")
    if document_id is not None:
        query = query.where(Chunk.document_id == document_id)          # 資料を1つに絞る
    with tracer.start_as_current_span("rag.search") as span:          # 検索にかかった時間を、トレースに残す
        # 絞り込みで件数が足りないときは、インデックスを続けて探す（pgvector 0.8 から）
        session.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
        rows = session.exec(query.order_by(distance).limit(k)).all()   # 近い順に k 件だけ、データベースが選ぶ
        span.set_attribute("rag.top_k", k)
        span.set_attribute("rag.hits", len(rows))
        if rows:
            span.set_attribute("rag.best_score", round(1 - rows[0][1], 3))
    return [(chunk, 1 - d) for chunk, d in rows]                       # 近さ（1 に近いほど似ている）にして返す
