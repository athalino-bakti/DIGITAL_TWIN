"""twinner.baseline_snapshot.as_of: tanggal data snapshot berlaku

Simulasi dan modul Digital Twin memakai "hari ini" yang sama: `as_of` adalah tanggal data yang
dibekukan berlaku (bawaannya hari snapshot diambil), dan simulasi mulai pada hari kerja pertama
sejak tanggal itu. Snapshot lama tidak punya nilai ini (NULL) dan tetap memakai aturan lama:
hari kerja pertama setelah realisasi terakhir yang tercatat.

Revision ID: 0034
Revises: 0033
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0034"
down_revision: Union[str, Sequence[str], None] = "0033"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "twinner"


def upgrade() -> None:
    op.add_column("baseline_snapshot", sa.Column("as_of", sa.Date(), nullable=True), schema=SCHEMA)


def downgrade() -> None:
    op.drop_column("baseline_snapshot", "as_of", schema=SCHEMA)
