"""資料に質問して答える処理（窓口の /ask と、評価のスクリプトの両方から使う）"""
from dataclasses import dataclass

import numpy as np
from sqlmodel import Session

from app import config
from app.llm.base import Message
from app.models import Document
from app.rag.prompt import RAG_SYSTEM, build_prompt
from app.rag.store import search

NOT_FOUND = "関係する資料が見つかりませんでした。質問の言葉を変えるか、担当者にお問い合わせください。"


@dataclass
class Hit:
    document: str      # 資料の名前
    text: str          # チャンクの本文
    score: float       # 近さ（1 に近いほど似ている）


@dataclass
class Answer:
    text: str
    hits: list[Hit]
    called_llm: bool   # 答えを作る AI を呼んだか（呼ばなければ、費用は記録しない）


async def answer_question(session: Session, llm, question: str,
                          document_id: int | None = None) -> Answer:
    q = np.array((await llm.embed([question], kind="query"))[0])               # ① 質問もベクトルに
    found = search(session, q, k=config.TOP_K, document_id=document_id)        # ② 近いチャンクを上位から
    hits = [Hit(session.get(Document, c.document_id).filename, c.text, score) for c, score in found]
    if not hits or hits[0].score < config.MIN_SCORE:
        # どれも遠すぎる → AI を呼ばずに返す（呼び出しを減らし、作り話も防ぐ）
        return Answer(NOT_FOUND, hits, called_llm=False)
    prompt = build_prompt([h.text for h in hits], question)                    # ③ プロンプトを組み立てる
    text = await llm.generate([Message(role="user", content=prompt)], system=RAG_SYSTEM)
    return Answer(text, hits, called_llm=True)                                  # ④ 回答と出典
