"""RAG の簡単な評価（質問のセットを /ask に送り、出典と回答を確かめる）
使い方: サーバーを起動し、3つの資料を登録してから
        uv run python scripts/eval_rag.py
        （別の質問セットを使うときは、ファイルを指定する: uv run python scripts/eval_rag.py eval/ex5_questions.json）
ログインが必要です。環境変数 TOKEN にトークンを入れてから実行してください。
・document が null の質問は「資料にない質問」。分からないと答えれば合格
・1分あたりの回数の上限（RATE_PER_MINUTE）を超えないよう、1問ごとに少し待ちます
"""
import json
import os
import sys
import time
from pathlib import Path

import httpx

URL = "http://127.0.0.1:8000/ask"
WAIT_SECONDS = 7
headers = {"Authorization": f"Bearer {os.environ.get('TOKEN', '')}"}
QUESTIONS = sys.argv[1] if len(sys.argv) > 1 else "eval/questions.json"
questions = json.loads(Path(QUESTIONS).read_text(encoding="utf-8"))

hit = ok = 0
for i, q in enumerate(questions, 1):
    r = httpx.post(URL, json={"question": q["question"]}, headers=headers, timeout=120)
    if r.status_code != 200:
        sys.exit(f"エラー {r.status_code}: {r.text}")
    body = r.json()
    answer = body["answer"]
    top = body["sources"][0]["document"] if body["sources"] else None
    if q["document"] is None:
        # 資料にない質問 → 「見つかりませんでした」か「分かりません」と答えていれば合格
        good_source = True
        good_answer = "見つかりませんでした" in answer or "分かりません" in answer or "分から" in answer
    else:
        good_source = top == q["document"]                       # 一番近いチャンクが、正しい資料から来たか
        good_answer = all(k in answer for k in q["keywords"])    # 回答に、大事な言葉が入っているか
    hit += good_source
    ok += good_answer
    mark = "○" if good_source and good_answer else "×"
    score = body["sources"][0]["score"] if body["sources"] else "-"
    print(f"{mark} {i:2}. {q['question']}")
    print(f"      出典: {top}（近さ {score}）  回答: {answer[:60].replace(chr(10), ' ')}")
    if i < len(questions):
        time.sleep(WAIT_SECONDS)

n = len(questions)
print(f"\n出典が正しかった: {hit}/{n}　回答が正しかった: {ok}/{n}")
