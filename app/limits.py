"""使いすぎを防ぐ（レート制限・1日の上限）と、利用量の記録"""
from datetime import datetime, timedelta, timezone

import structlog
from fastapi import Depends, HTTPException
from opentelemetry import trace
from sqlmodel import Session, func, select

from app import config
from app.auth import get_current_user
from app.costs import cost_usd
from app.db import get_session
from app.models import UsageLog, User

log = structlog.get_logger("app.limits")

JST = timezone(timedelta(hours=9))     # 「1日」は日本時間の0時で区切る


def today_start() -> datetime:
    """日本時間の今日の0時を、保存と同じ UTC にして返す"""
    return datetime.now(JST).replace(hour=0, minute=0, second=0,
                                     microsecond=0).astimezone(timezone.utc)


def count_usage(session: Session, user_id: int, since: datetime) -> int:
    return session.exec(select(func.count()).select_from(UsageLog)
                        .where(UsageLog.user_id == user_id,
                               UsageLog.created_at >= since)).one()


def tokens_today(session: Session, user_id: int) -> int:
    start = today_start()
    total = session.exec(select(func.sum(UsageLog.input_tokens + UsageLog.output_tokens))
                         .where(UsageLog.user_id == user_id,
                                UsageLog.created_at >= start)).one()
    return total or 0


def cost_today(session: Session, user_id: int) -> float:
    total = session.exec(select(func.sum(UsageLog.cost_usd))
                         .where(UsageLog.user_id == user_id,
                                UsageLog.created_at >= today_start())).one()
    return total or 0.0


def check_limits(user: User = Depends(get_current_user),
                 session: Session = Depends(get_session)) -> User:
    since = datetime.now(timezone.utc) - timedelta(minutes=1)
    if count_usage(session, user.id, since) >= config.RATE_PER_MINUTE:
        raise HTTPException(429, "短い時間に使いすぎています。1分ほど待ってからお試しください",
                            headers={"Retry-After": "60"})
    if tokens_today(session, user.id) >= config.DAILY_TOKEN_LIMIT:
        raise HTTPException(429, "本日の利用上限に達しました。明日また使えます")
    if cost_today(session, user.id) >= config.DAILY_COST_LIMIT_USD:     # 費用の上限（日ごとの集計で止める）
        raise HTTPException(429, "本日の利用上限（費用）に達しました。明日また使えます")
    return user


def record_usage(session: Session, user_id: int, endpoint: str, llm) -> None:
    """AI を呼んだあとに、使ったトークンと費用を記録する（相談の本文は記録しない）"""
    usage, model = llm.last_usage, llm.model
    cost = cost_usd(model, usage)
    session.add(UsageLog(user_id=user_id, endpoint=endpoint, model=model,
                         input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                         thinking_tokens=usage.thinking_tokens, cached_tokens=usage.cached_tokens,
                         cost_usd=cost))
    session.commit()
    # トレースにも残す（どのリクエストがいくらかかったかを、Phoenix で見られる）
    trace.get_current_span().set_attribute("app.cost_usd", cost)
    log.info("利用量を記録しました", endpoint=endpoint, model=model, cost_usd=cost)
