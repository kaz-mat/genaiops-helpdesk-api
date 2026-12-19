"""チャットの窓口（会話の履歴・ログイン・使いすぎの制限を加えた）"""
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import config
from app import db
from app.db import get_session
from app.history import get_conversation, recent_messages, save_pair
from app.limits import check_limits, record_usage
from app.llm.base import LLMClient, LLMError, Message
from app.llm.factory import get_llm
from app.models import User

router = APIRouter(tags=["chat"])

SYSTEM_PROMPT = ("あなたは、みらい商事の社内ヘルプデスクです。社員からの質問に、"
                 "丁寧に、簡潔に答えてください。分からないことは、分からないと答えてください。")
HISTORY_TURNS = config.HISTORY_TURNS


class ChatRequest(BaseModel):
    conversation_id: int | None = None      # 続きを話したい会話の番号（無ければ新しい会話）
    message: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
    conversation_id: int


def to_sse(text: str) -> str:
    return f"data: {json.dumps(text, ensure_ascii=False)}\n\n"


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest,
               user: User = Depends(check_limits),
               session: Session = Depends(get_session),
               llm: LLMClient = Depends(get_llm)):
    conv = get_conversation(session, req.conversation_id, user, req.message)
    history = recent_messages(session, conv.id, HISTORY_TURNS)
    messages = history + [Message(role="user", content=req.message)]
    try:
        answer = await llm.generate(messages, system=SYSTEM_PROMPT)
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e))   # 失敗したときは、メッセージ（質問と回答）は保存しない
    save_pair(session, conv.id, req.message, answer)
    record_usage(session, user.id, "/chat", llm)
    return ChatResponse(answer=answer, conversation_id=conv.id)


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest,
                      user: User = Depends(check_limits),
                      session: Session = Depends(get_session),
                      llm: LLMClient = Depends(get_llm)):
    conv = get_conversation(session, req.conversation_id, user, req.message)
    messages = recent_messages(session, conv.id, HISTORY_TURNS) + [
        Message(role="user", content=req.message)]
    conversation_id, user_id = conv.id, user.id

    async def events():
        pieces = []
        try:
            async for piece in llm.stream(messages, SYSTEM_PROMPT):
                pieces.append(piece)
                yield to_sse(piece)
        except Exception as e:
            message = str(e) if isinstance(e, LLMError) else "AI の呼び出しに失敗しました"
            yield f"event: error\n{to_sse(message)}"
            return
        # 送り終えてから保存する（ストリーミング中は、新しいセッションを開いて使う）
        with Session(db.engine) as s:
            save_pair(s, conversation_id, req.message, "".join(pieces))
            record_usage(s, user_id, "/chat/stream", llm)
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"X-Conversation-Id": str(conversation_id)})
