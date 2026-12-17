"""Perbandingan mandays task dengan rentang hari master kompleksitas D-04 (DIG-237).

Menjawab apakah `min_days`, `max_days`, dan level yang dipakai RLI sesuai dengan data task:
- estimasi = `estimated_days` D-05, semua task selain dropped;
- aktual = hari kerja dari `actual_start` sampai `actual_finish` (tanpa akhir pekan dan libur
  D-11), hanya task done. Ini durasi pengerjaan, bukan jam kerja, karena D-05 tidak mencatat jam.
"""

from dataclasses import dataclass, field
from statistics import fmean

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.data.enums import TaskStatus
from app.modules.data.models import ComplexityLevel, Task
from app.modules.data.service import holiday_dates
from app.modules.data.workdays import count_working_days


class ComplexityMandays(BaseModel):
    complexity_id: str
    complexity_name: str
    min_days: float
    max_days: float
    load_weight: float
    task_count: int = Field(description="Task selain dropped")
    estimated_total: float
    estimated_avg: float | None
    below_range: int = Field(description="Task dengan estimasi di bawah min_days")
    above_range: int = Field(description="Task dengan estimasi di atas max_days")
    done_count: int
    actual_avg: float | None = Field(description="Rata-rata durasi aktual task done (hari kerja)")


@dataclass
class _Days:
    estimated: list[float] = field(default_factory=list)
    actual: list[int] = field(default_factory=list)


def _avg(values: list) -> float | None:
    return round(fmean(values), 2) if values else None


def compare_mandays(db: Session, project_id: str | None = None) -> list[ComplexityMandays]:
    """Satu baris per level, urut dari rentang hari terbesar."""
    levels = db.scalars(
        select(ComplexityLevel).order_by(
            ComplexityLevel.max_days.desc(), ComplexityLevel.complexity_id
        )
    ).all()
    query = select(
        Task.complexity_id, Task.estimated_days, Task.status, Task.actual_start, Task.actual_finish
    ).where(Task.status != TaskStatus.DROPPED)
    if project_id is not None:
        query = query.where(Task.project_id == project_id)
    holidays = holiday_dates(db)
    days = {level.complexity_id: _Days() for level in levels}
    for row in db.execute(query):
        bucket = days[row.complexity_id]
        bucket.estimated.append(row.estimated_days)
        if row.status == TaskStatus.DONE and row.actual_start and row.actual_finish:
            bucket.actual.append(count_working_days(row.actual_start, row.actual_finish, holidays))

    result = []
    for level in levels:
        found = days[level.complexity_id]
        result.append(
            ComplexityMandays(
                complexity_id=level.complexity_id,
                complexity_name=level.complexity_name,
                min_days=level.min_days,
                max_days=level.max_days,
                load_weight=level.load_weight,
                task_count=len(found.estimated),
                estimated_total=round(sum(found.estimated), 2),
                estimated_avg=_avg(found.estimated),
                below_range=sum(value < level.min_days for value in found.estimated),
                above_range=sum(value > level.max_days for value in found.estimated),
                done_count=len(found.actual),
                actual_avg=_avg(found.actual),
            )
        )
    return result
