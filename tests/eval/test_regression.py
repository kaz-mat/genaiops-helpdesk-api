"""評価の回帰テスト（答えが決まっている判定だけ。判定役は使わない）
本物の Gemini を呼ぶので、回数の上限に当たらないよう、生成を伴うテストは件数を絞って間を空ける
"""
import asyncio
import json
import time
from pathlib import Path

import numpy as np
import pytest
from sqlmodel import select

from app import config
from app.agent import run_agent
from app.models import Document, User
from app.rag.answer import answer_question
from app.rag.store import search
from app.tools.base import ToolContext
from evaluation.checks import check_answer, found_document, recall_at_k

EVAL = Path(__file__).resolve().parents[2] / "evaluation"
DATASET = json.loads((EVAL / "dataset.json").read_text(encoding="utf-8"))
BASELINE = json.loads((EVAL / "baseline.json").read_text(encoding="utf-8"))
BY_ID = {item["id"]: item for item in DATASET}
WAIT_SECONDS = 5


def test_retrieval_recall(session, llm):
    """検索: 根拠の資料が上位 TOP_K 件に入る割合が、基準値以上か（埋め込みだけなので速い）"""
    async def sources_of(question: str) -> list[str]:
        q = np.array((await llm.embed([question], kind="query"))[0])
        return [session.get(Document, c.document_id).filename for c, _ in search(session, q, k=config.TOP_K)]

    async def run() -> list[dict]:
        return [{"found_document": found_document(item, await sources_of(item["question"]), config.TOP_K)}
                for item in DATASET]
    results = asyncio.run(run())
    assert recall_at_k(results, config.TOP_K) >= BASELINE["recall_at_k"]


@pytest.mark.parametrize("item_id", ["q01", "q06", "q13", "q10", "q18"])
def test_answer_checks(session, llm, item_id):
    """答え: 出典の番号・大事な言葉・資料に無い質問への「分からない」を、コードで確かめる"""
    item = BY_ID[item_id]
    result = asyncio.run(answer_question(session, llm, item["question"]))
    time.sleep(WAIT_SECONDS)
    checks = check_answer(item, result.text)
    assert all(checks.values()), f"{checks} 回答: {result.text}"


def tools_used(session, llm, message: str) -> list[str]:
    """アシスタントに相談して、使った道具の名前を順に返す"""
    ctx = ToolContext(user=session.exec(select(User)).first(), session=session, llm=llm)

    async def run() -> list[str]:
        return [e.step["tool"] async for e in run_agent(llm, message, ctx) if e.kind == "step"]
    names = asyncio.run(run())
    time.sleep(WAIT_SECONDS)
    return names


def test_tool_choice_documents(session, llm):
    """ツールの選択: 規程の質問には search_documents を使い、問い合わせは登録しない"""
    names = tools_used(session, llm, "リモートワークは週に何日までできますか")
    assert "search_documents" in names
    assert "create_ticket" not in names


def test_tool_choice_business_days(session, llm):
    """ツールの選択: 営業日の計算は add_business_days に任せる"""
    names = tools_used(session, llm, "2026-10-07 から3営業日後は何日ですか")
    assert "add_business_days" in names
