"""chunk embedding vector

Revision ID: f0e582065a03
Revises: f7b4b750a935
Create Date: 2026-10-20 08:01:43.357191

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel  # SQLModel の文字列の型（AutoString）を使うため
import pgvector  # pgvector の vector 型を使うため
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'f0e582065a03'
down_revision: Union[str, Sequence[str], None] = 'f7b4b750a935'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")       # pgvector の拡張機能を有効にする（自動生成には出ない）
    # 自動生成は「NOT NULL の列を足して、古い列を消す」だった（行があると失敗し、埋め込みも消える）→ 手で4段に直した
    op.add_column('chunk', sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=768), nullable=True))  # ① 空でよい列を足す
    op.execute("UPDATE chunk SET embedding = vector::text::vector")                                           # ② JSON の数値のリストを写す
    op.alter_column('chunk', 'embedding', nullable=False)                                                     # ③ 写し終えてから NOT NULL に
    op.drop_column('chunk', 'vector')                                                                         # ④ 古い列を消す


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column('chunk', sa.Column('vector', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True))
    op.execute("UPDATE chunk SET vector = embedding::text::json")
    op.drop_column('chunk', 'embedding')
