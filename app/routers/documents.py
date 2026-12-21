"""資料の窓口（アップロード・一覧・削除）"""
from fastapi import (APIRouter, BackgroundTasks, Depends, HTTPException,
                     UploadFile)
from sqlmodel import Session, select

from app import config
from app.auth import get_current_user
from app.db import get_session
from app.llm.base import LLMClient
from app.llm.factory import get_llm
from app.models import Chunk, Document, DocumentRead, User
from app.rag.ingest import ingest

router = APIRouter(tags=["documents"])


@router.post("/documents", status_code=202, response_model=DocumentRead)
async def upload(file: UploadFile, tasks: BackgroundTasks,
                 user: User = Depends(get_current_user),
                 session: Session = Depends(get_session),
                 llm: LLMClient = Depends(get_llm)):
    name = file.filename or ""
    if not name.lower().endswith((".md", ".pdf")):
        raise HTTPException(status_code=400, detail="Markdown（.md）か PDF（.pdf）の資料だけ受け付けます")
    data = await file.read()
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="資料が大きすぎます（1MB まで）")
    doc = Document(user_id=user.id, filename=name, status="processing", size_bytes=len(data))
    session.add(doc)
    session.commit()
    session.refresh(doc)
    tasks.add_task(ingest, doc.id, name, data, llm)    # 埋め込みは、レスポンスを返したあとに裏で
    return doc


@router.get("/documents", response_model=list[DocumentRead])
def list_documents(user: User = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return session.exec(select(Document).order_by(Document.id)).all()


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int,
                    user: User = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    # このコースでは、ログインした人なら誰でも消せる（本番では管理者だけに絞る）
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="資料が見つかりません")
    # 資料を消したら、チャンクとベクトルも一緒に消す（古い規程をもとに答えないように）
    for chunk in session.exec(select(Chunk).where(Chunk.document_id == document_id)):
        session.delete(chunk)
    session.delete(doc)
    session.commit()
