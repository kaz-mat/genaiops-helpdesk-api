"""登録・ログイン・自分の利用量"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select

from app import config
from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.db import get_session
from app.limits import cost_today, count_usage, today_start, tokens_today
from app.models import Token, UsageSummary, User, UserCreate, UserRead

router = APIRouter(tags=["auth"])


@router.post("/auth/register", status_code=201, response_model=UserRead)
def register(data: UserCreate, session: Session = Depends(get_session)):
    if session.exec(select(User).where(User.email == data.email)).first():
        raise HTTPException(status_code=409, detail="このメールアドレスは登録済みです")
    user = User(email=data.email, password_hash=hash_password(data.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.post("/auth/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(),
          session: Session = Depends(get_session)):
    # /docs の Authorize ボタンと同じ形（username にメールアドレスを入れる）
    user = session.exec(select(User).where(User.email == form.username)).first()
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="メールアドレスかパスワードが違います")
    return Token(access_token=create_access_token(user.id))


@router.get("/me/usage", response_model=UsageSummary)
def my_usage(user: User = Depends(get_current_user),
             session: Session = Depends(get_session)):
    start = today_start()
    return UsageSummary(requests_today=count_usage(session, user.id, start),
                        tokens_today=tokens_today(session, user.id),
                        cost_today_usd=round(cost_today(session, user.id), 6),
                        daily_token_limit=config.DAILY_TOKEN_LIMIT,
                        daily_cost_limit_usd=config.DAILY_COST_LIMIT_USD,
                        rate_per_minute=config.RATE_PER_MINUTE)
