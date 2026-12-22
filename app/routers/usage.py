"""利用量と費用の集計の窓口（このコースでは、ログインした人なら誰でも見られる。本番では管理者だけに絞る）"""
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, func, select

from app.auth import get_current_user
from app.db import get_session
from app.limits import JST, today_start
from app.models import DailyCost, UsageLog, User

router = APIRouter(tags=["usage"])


@router.get("/usage/daily", response_model=list[DailyCost])
def daily_costs(days: int = Query(7, ge=1, le=31),
                user: User = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """日本時間の日ごと・利用者ごとに、回数・トークン・費用を合計する（新しい日から）"""
    rows = []
    for i in range(days):
        start = today_start() - timedelta(days=i)              # その日の0時（日本時間）
        end = start + timedelta(days=1)
        query = (select(User.email,
                        func.count(UsageLog.id),
                        func.sum(UsageLog.input_tokens + UsageLog.output_tokens + UsageLog.thinking_tokens),
                        func.sum(UsageLog.cost_usd))
                 .join(User, User.id == UsageLog.user_id)
                 .where(UsageLog.created_at >= start, UsageLog.created_at < end)
                 .group_by(User.email)
                 .order_by(User.email))
        for email, requests, tokens, cost in session.exec(query):
            rows.append(DailyCost(date=start.astimezone(JST).date().isoformat(), email=email,
                                  requests=requests, tokens=tokens or 0, cost_usd=round(cost or 0, 6)))
    return rows
