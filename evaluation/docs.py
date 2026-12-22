"""評価用のデータベースに、社内規程（docs/）を取り込む（評価のテストと CI から使う）"""
from pathlib import Path

from sqlmodel import Session, select

from app import db
from app.models import Document, User
from app.rag.ingest import ingest

DOCS = Path(__file__).resolve().parent.parent / "docs"


async def load_docs(llm) -> None:
    """docs/ の資料を1つずつ取り込む（すでに ready の資料は飛ばす）。db.engine のデータベースに入れる"""
    with Session(db.engine) as session:
        user = session.exec(select(User).where(User.email == "eval@example.com")).first()
        if user is None:
            user = User(email="eval@example.com", password_hash="-")       # ログインには使わない
            session.add(user)
            session.commit()
            session.refresh(user)
        ready = set(session.exec(select(Document.filename).where(Document.status == "ready")).all())
        ids = []
        for path in sorted(DOCS.iterdir()):
            if path.name in ready:
                continue
            doc = Document(user_id=user.id, filename=path.name, content=path.read_bytes())
            session.add(doc)
            session.commit()
            ids.append(doc.id)
    for doc_id in ids:
        await ingest(doc_id, llm)
