"""データベースの中身を表示する（SQLite でも PostgreSQL でも）
使い方: uv run python scripts/show_db.py            … .env の DATABASE_URL のデータベース
        uv run python scripts/show_db.py helpdesk.db … SQLite のファイル（移す前のデータと比べるとき）
・テーブルごとの行数と、先頭3行を表示する（中身を書き換えることはない）
"""
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # helpdesk-api の app を読み込めるように
from app import config

url = f"sqlite:///{sys.argv[1]}" if len(sys.argv) > 1 else config.DATABASE_URL
engine = create_engine(url)
with engine.connect() as con:
    for table in sorted(inspect(con).get_table_names()):
        count = con.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar()
        print(f"■ {table}（{count}行）")
        for row in con.execute(text(f'SELECT * FROM "{table}" LIMIT 3')):
            print("   ", tuple(str(v)[:40] if v is not None else None for v in row))
