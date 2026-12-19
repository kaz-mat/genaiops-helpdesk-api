"""会話の履歴（持ち主の確認・直近の履歴の取り出し・質問と回答の保存）"""
from fastapi import HTTPException
from sqlmodel import Session, select

from app import models
from app.llm.base import Message


def own_conversation(session: Session, conversation_id: int,
                     user: models.User) -> models.Conversation:
    """本人の会話だけを返す。無い・他人の会話は、どちらも 404（他人の会話があることすら知らせない）"""
    conversation = session.get(models.Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="会話が見つかりません")
    return conversation


def get_conversation(session: Session, conversation_id: int | None,
                     user: models.User, first_message: str = "") -> models.Conversation:
    """番号があれば本人の会話を探し、無ければ新しい会話を作る"""
    if conversation_id is not None:
        return own_conversation(session, conversation_id, user)
    conversation = models.Conversation(title=first_message[:30] or "新しい会話",
                                       user_id=user.id)
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return conversation


def recent_messages(session: Session, conversation_id: int, turns: int) -> list[Message]:
    """直近の turns 往復（= turns×2 件）を取り出し、古い順に並べ直して、共通の形で返す"""
    rows = session.exec(
        select(models.Message)
        .where(models.Message.conversation_id == conversation_id)
        .order_by(models.Message.id.desc())
        .limit(turns * 2)).all()
    return [Message(role=r.role, content=r.content) for r in reversed(rows)]


def save_pair(session: Session, conversation_id: int, question: str, answer: str) -> None:
    """AI の回答が返ってきてから、質問と回答をまとめて保存する"""
    session.add(models.Message(conversation_id=conversation_id, role="user", content=question))
    session.add(models.Message(conversation_id=conversation_id, role="assistant", content=answer))
    session.commit()
