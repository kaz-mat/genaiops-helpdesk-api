"""評価を回す: uv run python -m evaluation.run          … コードの判定だけ
             uv run python -m evaluation.run --judge  … 判定役も使う
・評価データ（dataset.json）の質問に、アプリと同じ処理（answer_question）で答えさせて採点する
・先に API のときと同じ準備（PostgreSQL・資料の取り込み・.env の GEMINI_API_KEY）が要る
・結果は evaluation/results.json に保存する。トレースは Phoenix にも残る（trace_id で探せる）
・Gemini の無料枠の回数の上限に当たらないよう、1問ごとに間を空ける
"""
import argparse
import asyncio
import json
from pathlib import Path

from sqlmodel import Session

from app import config
from app.db import engine
from app.llm.factory import get_llm
from app.logs import setup_logging
from app.rag.answer import answer_question
from app.telemetry import setup_tracing, tracer
from evaluation.checks import check_answer, found_document, recall_at_k
from evaluation.judge import judge

HERE = Path(__file__).parent
WAIT_SECONDS = 5


async def main(use_judge: bool, k: int, use_cache: bool = True) -> list[dict]:
    items = json.loads((HERE / "dataset.json").read_text(encoding="utf-8"))
    llm = get_llm()
    results = []
    for n, item in enumerate(items, 1):
        with tracer.start_as_current_span("eval.item") as span, Session(engine) as session:
            span.set_attribute("eval.id", item["id"])
            result = await answer_question(session, llm, item["question"])
            trace_id = format(span.get_span_context().trace_id, "032x")
        sources = [h.document for h in result.hits]
        checks = check_answer(item, result.text)
        row = {"id": item["id"], "category": item["category"], "question": item["question"],
               "answer": result.text, "sources": sources, "texts": [h.text for h in result.hits],
               "found_document": found_document(item, sources, k),
               "checks": checks, "code_pass": all(checks.values()), "trace_id": trace_id}
        if use_judge:
            await asyncio.sleep(WAIT_SECONDS)
            verdict, cached = await judge(llm, item["question"], row["texts"], result.text, use_cache)
            row["judge"], row["judge_reason"] = verdict.verdict, verdict.reason
        results.append(row)
        mark = "○" if row["code_pass"] and row.get("judge", "PASS") == "PASS" else "×"
        print(f"{mark} {item['id']} {item['question'][:30]}  出典: {sources[:1]}  "
              f"コード: {checks}  判定役: {row.get('judge', '-')}")
        if n < len(items):
            await asyncio.sleep(WAIT_SECONDS)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--judge", action="store_true", help="判定役も使う")
    parser.add_argument("--k", type=int, default=config.TOP_K, help="Recall@k の k")
    args = parser.parse_args()
    setup_logging("WARNING")                      # 評価の表示を見やすくするため、ログは注意以上だけ
    setup_tracing("helpdesk-eval")
    results = asyncio.run(main(args.judge, args.k))
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    n = len(results)
    print(f"\nRecall@{args.k}（検索）: {recall_at_k(results, args.k):.2f}")
    print(f"コードの判定の合格: {sum(r['code_pass'] for r in results)}/{n}")
    if args.judge:
        print(f"判定役の合格: {sum(r['judge'] == 'PASS' for r in results)}/{n}")
