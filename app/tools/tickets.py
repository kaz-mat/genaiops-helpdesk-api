"""道具: 問い合わせの登録と検索"""
from pydantic import BaseModel, Field
from sqlmodel import select

from app.models import Category, Ticket
from app.tools.base import ToolContext, ToolSpec


class CreateTicketArgs(BaseModel):
    category: Category = Field(description="PC: パソコン・周辺機器 / アカウント: ログイン・パスワード / その他")
    summary: str = Field(min_length=1, max_length=200, description="困りごとの内容")


def create_ticket(category: str, summary: str, ctx: ToolContext) -> dict:
    """問い合わせを保存して、受付番号を返す（誰の登録かは、ログインしている本人で決まる）"""
    ticket = Ticket(user_id=ctx.user.id, category=category, summary=summary, detail=summary)
    ctx.session.add(ticket)
    ctx.session.commit()
    ctx.session.refresh(ticket)
    return {"ticket_id": ticket.id, "status": ticket.status}


CREATE_TICKET = ToolSpec(
    name="create_ticket",
    description=("社内ヘルプデスクに問い合わせを登録する。"
                 "PC やアカウントの困りごとで、利用者が修理や対応を依頼したいときに使う。"
                 "質問に答えるだけで済むときは使わない。"),
    args=CreateTicketArgs,
    func=create_ticket,
    progress="問い合わせを登録しています…",
    writes=True)


class SearchTicketsArgs(BaseModel):
    keyword: str | None = Field(default=None, max_length=50,
                                description="内容に含まれる言葉。省略すると最近のものから")


def search_tickets(keyword: str | None, ctx: ToolContext) -> dict:
    """本人が登録した問い合わせを、新しい順に5件まで返す（他の人の問い合わせは見せない）"""
    query = select(Ticket).where(Ticket.user_id == ctx.user.id)
    if keyword:
        query = query.where(Ticket.summary.contains(keyword))
    tickets = ctx.session.exec(query.order_by(Ticket.id.desc()).limit(5)).all()
    return {"tickets": [{"ticket_id": t.id, "category": t.category, "summary": t.summary,
                         "status": t.status, "created_at": t.created_at.date().isoformat()}
                        for t in tickets]}


SEARCH_TICKETS = ToolSpec(
    name="search_tickets",
    description="利用者本人が登録した問い合わせを検索し、受付番号と対応の状況を返す。",
    args=SearchTicketsArgs,
    func=search_tickets,
    progress="問い合わせを検索しています…")
