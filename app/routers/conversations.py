"""会話ログの CRUD（ログインした本人の会話だけを扱う）"""
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.auth import get_current_user
from app.db import get_session
from app.history import own_conversation
from app.models import (Conversation, ConversationCreate, ConversationRead,
                        ConversationUpdate, Message, MessageCreate, MessageRead, User)

router = APIRouter(tags=["conversations"])


@router.post("/conversations", status_code=201,
             response_model=ConversationRead)
def create_conversation(data: ConversationCreate,
                        user: User = Depends(get_current_user),
                        session: Session = Depends(get_session)):
    conversation = Conversation.model_validate(data, update={"user_id": user.id})
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return conversation


@router.get("/conversations",
            response_model=list[ConversationRead])
def list_conversations(offset: int = 0,
                       limit: int = Query(default=20, le=100),
                       user: User = Depends(get_current_user),
                       session: Session = Depends(get_session)):
    return session.exec(
        select(Conversation).where(Conversation.user_id == user.id)
        .offset(offset).limit(limit)).all()


@router.get("/conversations/{conversation_id}",
            response_model=ConversationRead)
def read_conversation(conversation_id: int,
                      user: User = Depends(get_current_user),
                      session: Session = Depends(get_session)):
    return own_conversation(session, conversation_id, user)


@router.patch("/conversations/{conversation_id}",
              response_model=ConversationRead)
def update_conversation(conversation_id: int, data: ConversationUpdate,
                        user: User = Depends(get_current_user),
                        session: Session = Depends(get_session)):
    conversation = own_conversation(session, conversation_id, user)
    conversation.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return conversation


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int,
                        user: User = Depends(get_current_user),
                        session: Session = Depends(get_session)):
    conversation = own_conversation(session, conversation_id, user)
    for message in session.exec(
            select(Message).where(Message.conversation_id == conversation_id)):
        session.delete(message)
    session.delete(conversation)
    session.commit()


@router.post("/conversations/{conversation_id}/messages", status_code=201,
             response_model=MessageRead)
def add_message(conversation_id: int, data: MessageCreate,
                user: User = Depends(get_current_user),
                session: Session = Depends(get_session)):
    own_conversation(session, conversation_id, user)
    message = Message(conversation_id=conversation_id, content=data.content)
    session.add(message)
    session.commit()
    session.refresh(message)
    return message


@router.get("/conversations/{conversation_id}/messages",
            response_model=list[MessageRead])
def list_messages(conversation_id: int,
                  user: User = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    own_conversation(session, conversation_id, user)
    return session.exec(
        select(Message).where(Message.conversation_id == conversation_id)
        .order_by(Message.id)).all()
