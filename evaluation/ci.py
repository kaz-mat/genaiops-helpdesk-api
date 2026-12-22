"""判定役の評価を N 回まわして平均し、基準値と比べる（GitHub Actions の手動のワークフローから使う）
使い方: uv run python -m evaluation.ci --runs 3
・DATABASE_URL のデータベースに docs/ を取り込んでから、evaluation.run を N 回まわす（判定のキャッシュは使わない）
・平均が基準値（baseline.json）を下回ったら、終了コード 1 で止める（ワークフローが赤になる）
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from app import config
from app.llm.factory import get_llm
from evaluation import run
from evaluation.checks import recall_at_k
from evaluation.docs import load_docs

HERE = Path(__file__).parent


async def main(runs: int) -> int:
    baseline = json.loads((HERE / "baseline.json").read_text(encoding="utf-8"))
    await load_docs(get_llm())
    rates = []
    for i in range(runs):
        results = await run.main(use_judge=True, k=config.TOP_K, use_cache=False)
        rate = sum(r["judge"] == "PASS" for r in results) / len(results)
        print(f"{i + 1}回目: 判定役の合格率 {rate:.2f}  Recall@{config.TOP_K} {recall_at_k(results, config.TOP_K):.2f}")
        rates.append(rate)
    average = sum(rates) / len(rates)
    print(f"平均 {average:.2f}（{runs}回・最小 {min(rates):.2f}・最大 {max(rates):.2f}）  基準値 {baseline['judge_pass_rate']}")
    return 0 if average >= baseline["judge_pass_rate"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    from app.logs import setup_logging
    setup_logging("WARNING")
    sys.exit(asyncio.run(main(args.runs)))
