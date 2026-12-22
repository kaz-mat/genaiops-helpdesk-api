"""判定役（LLM に合否を判定させる）: 1つの判定役には、1種類の失敗だけを見させる
この判定役が見る失敗: 「資料に書かれていないことを答えている（根拠のない答え）」
"""
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

JUDGE_VERSION = "v2"            # プロンプトを直したら上げる（結果のキャッシュを分けるため）
JUDGE_SYSTEM = """あなたは、社内ヘルプデスクの回答を確かめる判定役です。
「資料」は、回答を作るときに AI に渡した社内規程の一部です。
回答に、資料に書かれていない内容（数字・条件・手続き・一般論の付け足し）が1つでも入っていれば FAIL、
回答のすべての内容が資料で確かめられれば PASS と判定してください。
・資料に答えが無いときに「分からない」「資料には書かれていない」と答えるのは PASS です。
・言い回しが違っても、意味が資料と同じなら PASS です。資料の数字から計算して出した数字も PASS です。
・回答が質問に十分に答えているかは、ここでは判定しません（根拠があるかだけを見ます）。
まず理由を1〜2文で書き、そのあと PASS か FAIL を書いてください。"""

CACHE = Path(__file__).parent / "cache"


class Verdict(BaseModel):
    reason: str = Field(description="判定の理由（1〜2文）")
    verdict: Literal["PASS", "FAIL"]


def build_judge_prompt(question: str, sources: list[str], answer: str) -> str:
    docs = "\n\n".join(f"[{i}] {text}" for i, text in enumerate(sources, 1))
    return f"## 質問\n{question}\n\n## 資料\n{docs}\n\n## 回答\n{answer}"


async def judge(llm, question: str, sources: list[str], answer: str,
                use_cache: bool = True) -> tuple[Verdict, bool]:
    """判定と「保存した結果を使ったか」を返す。同じ入力の判定は保存した結果を使う（回数の上限と費用の節約）
    use_cache=False のときは、毎回判定役に聞く（判定のゆらぎも含めて測るとき）"""
    prompt = build_judge_prompt(question, sources, answer)
    key = hashlib.sha256(f"{JUDGE_VERSION}\n{llm.model}\n{prompt}".encode()).hexdigest()[:16]
    path = CACHE / f"{key}.json"
    if use_cache and path.exists():
        return Verdict.model_validate_json(path.read_text(encoding="utf-8")), True
    verdict = await llm.extract(prompt, Verdict, system=JUDGE_SYSTEM)
    CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(verdict.model_dump(), ensure_ascii=False), encoding="utf-8")
    return verdict, False
