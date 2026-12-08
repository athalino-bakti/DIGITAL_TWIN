"""Asal angka satu sel heatmap: beban, cuti, libur, dan mandays (DIG-237).

Memakai `load_inputs` dan `compute_cell` yang sama dengan heatmap (DIG-187), jadi jumlah
kontribusi di sini sama dengan angka selnya. Mandays adalah pembanding, bukan bagian formula RLI:
`estimated_days` task dibagi rata ke hari kerja jendela pengerjaannya, lalu diambil porsi minggu
ini. Task yang dikerjakan beberapa orang dihitung penuh untuk tiap orang, sama seperti bobot RLI.
"""

from dataclasses import asdict
from datetime import date

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.data.enums import AbsenceType
from app.modules.data.models import (
    Availability,
    ComplexityLevel,
    Holiday,
    Project,
    Task,
    WorkloadItem,
)
from app.modules.data.service import NotFoundError, holiday_dates
from app.modules.data.workdays import count_working_days
from app.modules.digital_twin import rli_config as cfg
from app.modules.digital_twin.heatmap_schemas import HeatmapCell
from app.modules.digital_twin.rli import (
    FRIDAY,
    Load,
    active_days,
    compute_cell,
    load_inputs,
    monday_of,
    week_days,
)


class MemberNotFoundError(NotFoundError):
    label = "Anggota"


class TaskContribution(BaseModel):
    task_id: str
    task_name: str
    project_name: str
    complexity_id: str
    complexity_name: str
    load_weight: float = Field(description="Bobot D-04 level kompleksitas task")
    estimated_days: float
    active_days: int = Field(description="Hari kerja minggu ini saat task aktif")
    contribution: float = Field(description="load_weight x active_days / working_days")
    mandays: float = Field(description="Porsi estimated_days yang jatuh di minggu ini")


class ItemContribution(BaseModel):
    item_id: str
    item_type: str
    severity: str | None
    is_hotfix: bool
    weight: float
    active_days: int
    contribution: float


class AbsenceInWeek(BaseModel):
    absence_type: AbsenceType
    date_start: date
    date_end: date
    working_days: int = Field(description="Hari kerja minggu ini yang hilang")


class HolidayInWeek(BaseModel):
    holiday_date: date
    holiday_name: str


class HeatmapCellDetail(BaseModel):
    resource_id: str
    resource_name: str
    capacity_reference: float = Field(description="Kapasitas acuan D-03 peran utama")
    working_days: int
    cell: HeatmapCell
    mandays_total: float
    tasks: list[TaskContribution]
    items: list[ItemContribution]
    absences: list[AbsenceInWeek]
    holidays: list[HolidayInWeek]


def week_mandays(estimated_days: float, load: Load, active: int, holidays: set[date]) -> float:
    """Porsi `estimated_days` untuk `active` hari, dibagi rata ke hari kerja jendela task."""
    start, end = load.periods[-1]
    return estimated_days * active / max(count_working_days(start, end, holidays), active, 1)


def build_detail(db: Session, resource_id: str, week_start: date, as_of: date) -> HeatmapCellDetail:
    monday = monday_of(week_start)
    friday = monday + FRIDAY
    inputs = load_inputs(db, monday, friday, as_of, resource_id=resource_id)
    if not inputs.members:
        raise MemberNotFoundError(resource_id)
    member = inputs.members[0]
    days = week_days(monday, inputs.holidays)

    def active_loads(loads: list[Load]) -> list[tuple[Load, int]]:
        pairs = [(load, active_days(days, load.periods)) for load in loads]
        return [(load, active) for load, active in pairs if active]

    task_loads = active_loads(inputs.tasks.get(resource_id, []))
    info = {
        row.Task.task_id: row
        for row in db.execute(
            select(Task, Project.project_name, ComplexityLevel.complexity_name)
            .join(Project, Project.project_id == Task.project_id)
            .join(ComplexityLevel, ComplexityLevel.complexity_id == Task.complexity_id)
            .where(Task.task_id.in_([load.ref for load, _ in task_loads]))
        )
    }
    all_holidays = holiday_dates(db)
    raw_mandays = []
    tasks = []
    for load, active in task_loads:
        row = info[load.ref]
        mandays = week_mandays(row.Task.estimated_days, load, active, all_holidays)
        raw_mandays.append(mandays)
        tasks.append(
            TaskContribution(
                task_id=row.Task.task_id,
                task_name=row.Task.task_name,
                project_name=row.project_name,
                complexity_id=row.Task.complexity_id,
                complexity_name=row.complexity_name,
                load_weight=load.weight,
                estimated_days=row.Task.estimated_days,
                active_days=active,
                contribution=round(load.weight * active / len(days), cfg.RLI_DECIMALS),
                mandays=round(mandays, 2),
            )
        )

    item_loads = active_loads(inputs.items.get(resource_id, []))
    item_info = {
        item.item_id: item
        for item in db.scalars(
            select(WorkloadItem).where(
                WorkloadItem.item_id.in_([load.ref for load, _ in item_loads])
            )
        )
    }
    items = [
        ItemContribution(
            item_id=load.ref,
            item_type=item_info[load.ref].item_type,
            severity=item_info[load.ref].severity,
            is_hotfix=item_info[load.ref].is_hotfix,
            weight=load.weight,
            active_days=active,
            contribution=round(load.weight * active / len(days), cfg.RLI_DECIMALS),
        )
        for load, active in item_loads
    ]

    absences = []
    for row in db.scalars(
        select(Availability)
        .where(
            Availability.resource_id == resource_id,
            Availability.absence_type.in_(list(cfg.ABSENCE_TYPES)),
            Availability.date_start <= friday,
            Availability.date_end >= monday,
        )
        .order_by(Availability.date_start)
    ):
        lost = active_days(days, ((row.date_start, row.date_end),))
        if lost:
            absences.append(
                AbsenceInWeek(
                    absence_type=row.absence_type,
                    date_start=row.date_start,
                    date_end=row.date_end,
                    working_days=lost,
                )
            )

    holidays = db.scalars(
        select(Holiday)
        .where(Holiday.holiday_date.between(monday, friday))
        .order_by(Holiday.holiday_date)
    )
    return HeatmapCellDetail(
        resource_id=member.resource_id,
        resource_name=member.resource_name,
        capacity_reference=member.capacity_reference,
        working_days=len(days),
        cell=HeatmapCell(**asdict(compute_cell(member, monday, inputs))),
        mandays_total=round(sum(raw_mandays), 2),
        tasks=sorted(tasks, key=lambda t: (-t.contribution, t.task_id)),
        items=sorted(items, key=lambda i: (-i.contribution, i.item_id)),
        absences=absences,
        holidays=[
            HolidayInWeek(holiday_date=h.holiday_date, holiday_name=h.holiday_name)
            for h in holidays
        ],
    )
