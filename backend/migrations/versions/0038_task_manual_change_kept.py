"""Nilai impor yang ditolak saat konflik dipertahankan (kept)

Jira: DIG-242 (story DIG-36). `kept_incoming` menyimpan nilai impor yang ditolak pengelola
master data saat konflik ditutup `kept`. Impor berikutnya yang membawa nilai yang sama tidak
menimpa nilai aplikasi dan tidak dilaporkan ulang; nilai impor lain (Project Plan sudah
berubah) diterapkan seperti biasa. Tabel internal J&C, tidak mengubah kontrak dengan tWinner.

Revision ID: 0038
Revises: 0037
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0038"
down_revision: Union[str, Sequence[str], None] = "0037"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "task_manual_change", sa.Column("kept_incoming", sa.String(length=50), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("task_manual_change", "kept_incoming")
