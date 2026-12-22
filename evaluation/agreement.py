"""判定役を、人の判定と比べる: uv run python -m evaluation.agreement
・judge_cases.json の各件（質問・資料・回答・人の判定 human）を判定役に判定させ、2つの率を出す
  失敗を見逃さない率       = 人が FAIL とした件のうち、判定役も FAIL とした割合
  正しい答えを失敗と言わない率 = 人が PASS とした件のうち、判定役も PASS とした割合
・一致率（全体で同じだった割合）だけを見ない。失敗が少ないと、見逃してばかりでも高く出る
"""
import asyncio
import json
from pathlib import Path

from app.llm.factory import get_llm
from evaluation.judge import JUDGE_VERSION, judge

HERE = Path(__file__).parent
WAIT_SECONDS = 5


async def main():
    cases = json.loads((HERE / "judge_cases.json").read_text(encoding="utf-8"))
    llm = get_llm()
    rows = []
    for case in cases:
        verdict, cached = await judge(llm, case["question"], case["sources"], case["answer"])
        rows.append((case, verdict))
        if not cached:
            await asyncio.sleep(WAIT_SECONDS)      # 回数の上限に当たらないよう、間を空ける
    fail = [(c, v) for c, v in rows if c["human"] == "FAIL"]
    ok = [(c, v) for c, v in rows if c["human"] == "PASS"]
    catch = sum(v.verdict == "FAIL" for _, v in fail) / len(fail)
    keep = sum(v.verdict == "PASS" for _, v in ok) / len(ok)
    print(f"判定役のプロンプト: {JUDGE_VERSION}（人の判定 FAIL {len(fail)}件・PASS {len(ok)}件）")
    print(f"失敗を見逃さない率:         {catch:.2f}")
    print(f"正しい答えを失敗と言わない率: {keep:.2f}")
    print("\n食い違った件:")
    for c, v in rows:
        if c["human"] != v.verdict:
            print(f"  {c['id']} 人: {c['human']} 判定役: {v.verdict}  回答: {c['answer'][:40]}")
            print(f"      判定役の理由: {v.reason}")


if __name__ == "__main__":
    asyncio.run(main())
