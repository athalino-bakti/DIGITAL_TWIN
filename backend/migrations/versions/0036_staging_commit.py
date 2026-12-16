"""staging_commit: riwayat commit TeamGit

Jira: DIG-121 (story DIG-27). Tabel internal J&C (DATA_CONTRACT 7.2), bukan bagian D-01 s.d.
D-11. Hak `jc_app` mengikuti default privileges migrasi 0014; `twinner_reader` tidak diberi akses.

Revision ID: 0036
Revises: 0034
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0036"
down_revision: Union[str, Sequence[str], None] = "0034"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "staging_commit"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("repository", sa.Text(), nullable=False),
        sa.Column("commit_hash", sa.String(length=64), nullable=False),
        sa.Column("project_id", sa.String(length=20), nullable=True),
        sa.Column("author_name", sa.Text(), nullable=False),
        sa.Column("author_email", sa.Text(), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("branch", sa.Text(), nullable=True),
        sa.Column("is_merge", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("task_code", sa.String(length=20), nullable=True),
        sa.Column("task_code_source", sa.String(length=10), nullable=True),
        sa.Column("raw", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("import_job_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "commit_hash ~ '^([0-9a-f]{40}|[0-9a-f]{64})$'",
            name=op.f("ck_staging_commit_commit_hash_format"),
        ),
        sa.CheckConstraint(
            "project_id ~ '^PRJ-[0-9]{3,}$'", name=op.f("ck_staging_commit_project_id_format")
        ),
        sa.CheckConstraint(
            "task_code ~ '^TSK-[0-9]{4,}$'", name=op.f("ck_staging_commit_task_code_format")
        ),
        sa.CheckConstraint(
            "task_code_source IN ('message', 'branch')",
            name=op.f("ck_staging_commit_task_code_source_valid"),
        ),
        sa.CheckConstraint(
            "(task_code IS NULL) = (task_code_source IS NULL)",
            name=op.f("ck_staging_commit_task_code_has_source"),
        ),
        sa.ForeignKeyConstraint(
            ["import_job_id"],
            ["import_job.job_id"],
            name=op.f("fk_staging_commit_import_job_id_import_job"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("repository", "commit_hash", name=op.f("pk_staging_commit")),
    )
    op.create_index("ix_staging_commit_task_code", TABLE, ["task_code"])
    op.create_index(
        "ix_staging_commit_project_id_committed_at", TABLE, ["project_id", "committed_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_staging_commit_project_id_committed_at", table_name=TABLE)
    op.drop_index("ix_staging_commit_task_code", table_name=TABLE)
    op.drop_table(TABLE)
