"""道具: 社内の資料の検索（RAG の検索を、道具として使う）"""
import numpy as np
from pydantic import BaseModel, Field

from app import config
from app.models import Document
from app.rag.store import search
from app.tools.base import ToolContext, ToolSpec


class SearchDocumentsArgs(BaseModel):
    query: str = Field(min_length=1, max_length=200, description="調べたい内容（例：有給休暇の申請）")


async def search_documents(query: str, ctx: ToolContext) -> dict:
    vector = (await ctx.llm.embed([query], kind="query"))[0]
    hits = search(ctx.session, np.array(vector), k=3)
    results = [{"document": ctx.session.get(Document, c.document_id).filename,
                "text": c.text} for c, score in hits if score >= config.MIN_SCORE]
    if not results:
        return {"results": [], "note": "関係する資料が見つかりませんでした"}
    return {"results": results}


SEARCH_DOCUMENTS = ToolSpec(
    name="search_documents",
    description=("みらい商事の社内規程（就業規則・経費精算規程・情報システム利用ガイド）を検索し、"
                 "関係する部分の本文を返す。規則や手続きを答えるときは、必ずこれで確かめる。"),
    args=SearchDocumentsArgs,
    func=search_documents,
    progress="規程を検索しています…")
