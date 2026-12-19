"""アシスタントの窓口（エージェント）: 道具を使いながら答える"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app import db
from app.agent import run_agent
from app.db import get_session
from app.limits import check_limits
from app.llm.base import LLMClient, LLMError
from app.llm.factory import get_llm
from app.models import AssistantRequest, AssistantResponse, Step, User
from app.routers.chat import to_sse
from app.tools.base import ToolContext

router = APIRouter(tags=["assistant"])


@router.post("/assistant", response_model=AssistantResponse)
async def assistant(req: AssistantRequest,
                    user: User = Depends(check_limits),
                    session: Session = Depends(get_session),
                    llm: LLMClient = Depends(get_llm)):
    ctx = ToolContext(user=user, session=session, llm=llm)
    steps, answer = [], ""
    try:
        async for event in run_agent(llm, req.message, ctx):
            if event.kind == "step":
                steps.append(Step(**event.step))
            elif event.kind == "answer":
                answer = event.text
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return AssistantResponse(answer=answer, steps=steps)


@router.post("/assistant/stream")
async def assistant_stream(req: AssistantRequest,
                           user: User = Depends(check_limits),
                           llm: LLMClient = Depends(get_llm)):
    user_id = user.id

    async def events():
        # ストリーミング中は、新しいセッションを開いて使う（会話の窓口と同じ）
        with Session(db.engine) as s:
            ctx = ToolContext(user=s.get(User, user_id), session=s, llm=llm)
            try:
                async for event in run_agent(llm, req.message, ctx, endpoint="/assistant/stream"):
                    if event.kind == "progress":
                        yield f"event: progress\n{to_sse(event.text)}"   # 途中経過
                    elif event.kind == "answer":
                        yield to_sse(event.text)                          # 最終的な答え
            except Exception as e:
                message = str(e) if isinstance(e, LLMError) else "AI の呼び出しに失敗しました"
                yield f"event: error\n{to_sse(message)}"
                return
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
