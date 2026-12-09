"""Story point per task (DIG-239, tabel internal J&C di DATA_CONTRACT 7.2).

Disimpan terpisah dari D-05 supaya Data Dictionary bersama tWinner tidak berubah. Story point
adalah ukuran relatif untuk perencanaan; RLI dan CPM tetap memakai D-04 dan `estimated_days`.
"""

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

STORY_POINTS = (1, 2, 3, 5, 8, 13, 21)


class TaskStoryPoint(Base):
    __tablename__ = "task_story_point"
    __table_args__ = (
        CheckConstraint(
            f"story_points IN ({', '.join(map(str, STORY_POINTS))})", name="story_points_valid"
        ),
    )

    task_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("tasks.task_id", ondelete="CASCADE"), primary_key=True
    )
    story_points: Mapped[int] = mapped_column(SmallInteger)
