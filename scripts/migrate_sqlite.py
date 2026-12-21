"""SQLite（helpdesk.db）のデータを PostgreSQL へ移す
使い方: uv run python scripts/migrate_sqlite.py [SQLite のファイル。省略すると helpdesk.db]
・先に uv run alembic upgrade head で、移す先（.env の DATABASE_URL）にテーブルを作っておく
・移す先のテーブルが空のときだけ動く（2回動かしても、データが二重にならない）
・移す元の SQLite のファイルは読むだけで、書き換えない
"""
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, func, insert, select, text
from sqlmodel import Session, SQLModel
from sqlmodel.sql.sqltypes import UTCDateTime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # helpdesk-api の app を読み込めるように
import app.models  # noqa: F401  モデルを読み込むと、SQLModel.metadata にテーブルが登録される
from app.db import engine

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "helpdesk.db")
RENAMED = {("document", "error"): "error_message",     # 名前を変えた列（古い名前 → 新しい名前）
           ("chunk", "vector"): "embedding"}


def convert(column, value):
    """② 変える: SQLite の値を、移す先の列の形に合わせる"""
    if value is None:
        return None
    if isinstance(column.type, (JSON, Vector)):         # 埋め込みは JSON の文字列 → 数値のリスト
        return json.loads(value) if isinstance(value, str) else value
    if isinstance(column.type, UTCDateTime):            # 日時は文字列 → UTC の日時
        dt = datetime.fromisoformat(value)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return value


if not SRC.exists():
    raise SystemExit(f"{SRC} が見つかりません（helpdesk-api のフォルダで実行してください）")

src = sqlite3.connect(SRC)
src.row_factory = sqlite3.Row
tables = SQLModel.metadata.sorted_tables               # 参照される側（user など）が先に来る順

with Session(engine) as session:
    for table in tables:
        if session.scalar(select(func.count()).select_from(table)):
            raise SystemExit(f"移す先の {table.name} にもうデータがあります。空のデータベースに移してください")

    counts = {}
    for table in tables:
        # ① 読む
        rows = src.execute(f'SELECT * FROM "{table.name}"').fetchall()
        # ② 変える（名前を変えた列は新しい名前に）
        new_rows = []
        for row in rows:
            data = {}
            for name in row.keys():
                new_name = RENAMED.get((table.name, name), name)
                data[new_name] = convert(table.c[new_name], row[name])
            new_rows.append(data)
        # ③ 書く
        if new_rows:
            session.execute(insert(table), new_rows)
        counts[table.name] = len(new_rows)

    # 番号の続き（シーケンス）を、移した番号の最大値に合わせる（次に足す行の番号がぶつからないように）
    for table in tables:
        session.execute(text(f"SELECT setval(pg_get_serial_sequence('\"{table.name}\"', 'id'), "
                             f"COALESCE((SELECT MAX(id) FROM \"{table.name}\"), 0) + 1, false)"))
    session.commit()                                    # ここで初めて確定（途中で失敗したら何も書かれない）

src.close()
for name, n in counts.items():
    print(f"{name}: {n}件")
print("移し終わりました")
