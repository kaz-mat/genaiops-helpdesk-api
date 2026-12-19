"""データベース（helpdesk.db）の中身を表示する
使い方: uv run python scripts/show_db.py
・テーブルの一覧と、各テーブルの先頭5行を表示する（中身を書き換えることはない）
"""
import sqlite3
from pathlib import Path

DB = Path("helpdesk.db")
if not DB.exists():
    raise SystemExit("helpdesk.db が見つかりません。API を1度起動すると作られます（helpdesk-api のフォルダで実行してください）")

con = sqlite3.connect(DB)
tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
for table in tables:
    count = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    columns = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]
    print(f"■ {table}（{count}行）: {', '.join(columns)}")
    for row in con.execute(f'SELECT * FROM "{table}" LIMIT 5'):
        print("   ", row)
con.close()
