"""資料に質問する窓口（出典つきで答える）"""
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app import config
from app.db import get_session
from app.limits import check_limits, record_usage
from app.llm.base import LLMClient, LLMError, Message
from app.llm.factory import get_llm
from app.models import AskRequest, AskResponse, Document, Source, User
from app.rag.prompt import RAG_SYSTEM, build_prompt
from app.rag.store import search

router = APIRouter(tags=["ask"])
NOT_FOUND = "関係する資料が見つかりませんでした。質問の言葉を変えるか、担当者にお問い合わせください。"


@router.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest,
              user: User = Depends(check_limits),
              session: Session = Depends(get_session),
              llm: LLMClient = Depends(get_llm)):
    try:
        q = np.array((await llm.embed([req.question], kind="query"))[0])   # ① 質問もベクトルに
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e))
    hits = search(session, q, k=config.TOP_K, document_id=req.document_id)  # ② 近いチャンクを上位から
    sources = [Source(document=session.get(Document, c.document_id).filename,
                      text=c.text[:80], score=round(score, 3)) for c, score in hits]
    if not hits or hits[0][1] < config.MIN_SCORE:
        # どれも遠すぎる → AI を呼ばずに返す（呼び出しを減らし、作り話も防ぐ）
        return AskResponse(answer=NOT_FOUND, sources=sources)
    prompt = build_prompt([c.text for c, _ in hits], req.question)         # ③ プロンプトを組み立てる
    try:
        answer = await llm.generate([Message(role="user", content=prompt)], system=RAG_SYSTEM)
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e))
    record_usage(session, user.id, "/ask", llm)
    return AskResponse(answer=answer, sources=sources)                     # ④ 回答と出典を返す
