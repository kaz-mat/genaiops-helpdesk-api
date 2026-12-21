"""procrastinate schema

Revision ID: c484158882ea
Revises: 833d2390f796
Create Date: 2026-10-20 08:15:11.026163

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel  # SQLModel の文字列の型（AutoString）を使うため
import pgvector  # pgvector の vector 型を使うため
from procrastinate.schema import SchemaManager


# revision identifiers, used by Alembic.
revision: str = 'c484158882ea'
down_revision: Union[str, Sequence[str], None] = '833d2390f796'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ジョブキュー（Procrastinate）のテーブル・関数を作る（SQL は Procrastinate が用意している）
    op.execute(SchemaManager.get_schema())


def downgrade() -> None:
    """Downgrade schema."""
    # 開発中に戻すときだけ: Procrastinate のテーブル・型・関数をすべて消す（ジョブの記録も消える）
    op.execute("DROP TABLE IF EXISTS procrastinate_events, procrastinate_periodic_defers, "
               "procrastinate_jobs, procrastinate_workers CASCADE")
    op.execute("""
        DO $$ DECLARE f regprocedure; BEGIN
          FOR f IN SELECT oid::regprocedure FROM pg_proc WHERE proname LIKE 'procrastinate%' LOOP
            EXECUTE 'DROP FUNCTION ' || f || ' CASCADE';
          END LOOP;
        END $$""")
    op.execute("DROP TYPE IF EXISTS procrastinate_job_status, procrastinate_job_event_type, "
               "procrastinate_job_to_defer_v1 CASCADE")
