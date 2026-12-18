"""task_story_point dan pelacakan perubahan kompleksitas

Jira: DIG-239 (story DIG-235). Dirantai setelah 0034 milik tWinner (PR #72).
Story point disimpan di tabel internal J&C, D-05 tidak berubah.
Kompleksitas yang diubah dari backlog dicatat di `task_manual_change` supaya impor berikutnya
(ETL DIG-134) tidak menimpanya tanpa konfirmasi.

Revision ID: 0035
Revises: 0034
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0035"
down_revision: Union[str, Sequence[str], None] = "0034"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "task_manual_change"
OLD_FIELDS = "'status', 'priority_rank', 'actual_start', 'actual_finish', 'dod_fulfilled'"
OLD_SOURCES = "'status_update', 'change_event', 'blocker'"


def _replace_checks(fields: str, sources: str) -> None:
    op.drop_constraint(op.f("ck_task_manual_change_field_valid"), TABLE, type_="check")
    op.drop_constraint(op.f("ck_task_manual_change_source_valid"), TABLE, type_="check")
    op.create_check_constraint(
        op.f("ck_task_manual_change_field_valid"), TABLE, f"field IN ({fields})"
    )
    op.create_check_constraint(
        op.f("ck_task_manual_change_source_valid"), TABLE, f"source IN ({sources})"
    )


def upgrade() -> None:
    op.create_table(
        "task_story_point",
        sa.Column("task_id", sa.String(length=20), nullable=False),
        sa.Column("story_points", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "story_points IN (1, 2, 3, 5, 8, 13, 21)",
            name=op.f("ck_task_story_point_story_points_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.task_id"],
            name=op.f("fk_task_story_point_task_id_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("task_id", name=op.f("pk_task_story_point")),
    )
    _replace_checks(f"{OLD_FIELDS}, 'complexity_id'", f"{OLD_SOURCES}, 'planning'")


def downgrade() -> None:
    op.execute(
        "DELETE FROM task_manual_change WHERE field = 'complexity_id' OR source = 'planning'"
    )
    _replace_checks(OLD_FIELDS, OLD_SOURCES)
    op.drop_table("task_story_point")
