"""資料に質問する窓口（出典つきで答える）"""
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.db import get_session
from app.limits import check_limits, record_usage
from app.llm.base import LLMClient, LLMError
from app.llm.factory import get_llm
from app.models import AskRequest, AskResponse, Source, User
from app.rag.answer import answer_question

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest,
              user: User = Depends(check_limits),
              session: Session = Depends(get_session),
              llm: LLMClient = Depends(get_llm)):
    try:
        result = await answer_question(session, llm, req.question, req.document_id)
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if result.called_llm:
        record_usage(session, user.id, "/ask", llm)
    sources = [Source(document=h.document, text=h.text[:80], score=round(h.score, 3)) for h in result.hits]
    return AskResponse(answer=result.text, sources=sources)
