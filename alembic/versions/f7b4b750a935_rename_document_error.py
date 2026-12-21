"""rename document error

Revision ID: f7b4b750a935
Revises: 0e77296636b9
Create Date: 2026-10-20 07:58:36.400025

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel  # SQLModel の文字列の型（AutoString）を使うため


# revision identifiers, used by Alembic.
revision: str = 'f7b4b750a935'
down_revision: Union[str, Sequence[str], None] = '0e77296636b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 自動生成は「列を足して、古い列を消す」だった（中身が消える）→ 名前の変更に手で直した
    op.alter_column('document', 'error', new_column_name='error_message')


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('document', 'error_message', new_column_name='error')
