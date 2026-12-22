"""資料の窓口（アップロード・一覧・削除）"""
import structlog
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlmodel import Session, select

from app import config
from app.auth import get_current_user
from app.db import get_session
from app.jobs import ingest_document
from app.models import Chunk, Document, DocumentRead, User
from app.telemetry import current_trace

router = APIRouter(tags=["documents"])
log = structlog.get_logger("app.documents")


@router.post("/documents", status_code=202, response_model=DocumentRead)
def upload(file: UploadFile,
           user: User = Depends(get_current_user),
           session: Session = Depends(get_session)):
    name = file.filename or ""
    if not name.lower().endswith((".md", ".pdf")):
        raise HTTPException(status_code=400, detail="Markdown（.md）か PDF（.pdf）の資料だけ受け付けます")
    data = file.file.read()            # 同期の関数なので、ファイルも同期で読む
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="資料が大きすぎます（1MB まで）")
    doc = Document(user_id=user.id, filename=name, status="processing",
                   size_bytes=len(data), content=data)            # 中身もデータベースに置く（ワーカーが読む）
    session.add(doc)
    session.commit()
    session.refresh(doc)
    # ジョブをキューに入れる（取り込みはワーカーが動かす）。トレースのしるしも一緒に渡す
    ingest_document.defer(document_id=doc.id, trace=current_trace())
    log.info("資料を受け付けました", document_id=doc.id, size_bytes=len(data))   # 中身・ファイル名は書かない
    return doc


@router.get("/documents", response_model=list[DocumentRead])
def list_documents(user: User = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return session.exec(select(Document).order_by(Document.id)).all()


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(document_id: int,
                 user: User = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="資料が見つかりません")
    return doc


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
