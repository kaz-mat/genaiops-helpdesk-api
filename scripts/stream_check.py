"""ストリーミングの確認用プログラム（届いたかけらを、届いた順にその場で表示する）
使い方: uv run python scripts/stream_check.py "質問の文章"
ログインが必要です。環境変数 TOKEN にトークン（/auth/login で受け取った値）を入れてから実行してください。
アシスタントを確かめるときは、2つ目に窓口を書く
       uv run python scripts/stream_check.py "質問の文章" /assistant/stream
"""
import json
import os
import sys

import httpx

PATH = sys.argv[2] if len(sys.argv) > 2 else "/chat/stream"
URL = "http://127.0.0.1:8000" + PATH
question = sys.argv[1] if len(sys.argv) > 1 else "有給休暇を取るときに気をつけることを、3つに分けて詳しく教えてください"
body = {"message": question}
headers = {"Authorization": f"Bearer {os.environ.get('TOKEN', '')}"}

event = ""
with httpx.stream("POST", URL, json=body, headers=headers, timeout=120) as r:
    if r.status_code != 200:
        r.read()
        sys.exit(f"エラー {r.status_code}: {r.text}")
    for line in r.iter_lines():
        if line == "data: [DONE]":
            break
        if line.startswith("event: "):
            event = line[7:]                      # 次の data の種類（error / progress）
        elif line.startswith("data: "):
            text = json.loads(line[6:])
            if event == "error":
                print("\nエラー:", text)
                break
            if event == "progress":
                print(f"（{text}）", flush=True)   # 途中経過
            else:
                print(text, end="", flush=True)
            event = ""
print()
