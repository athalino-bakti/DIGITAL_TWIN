"""Ambil D-11 holidays dari Google Calendar: tinjau dulu, lalu simpan yang dipilih (DIG-236)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.integrations.google_calendar.client import (
    CalendarError,
    CalendarNotConfiguredError,
    fetch_holidays,
)
from app.modules.auth.dependencies import require_permission
from app.modules.auth.permissions import Perm
from app.modules.data.models import Holiday
from app.modules.data.schemas import HolidayCreate
from app.modules.data.workdays import is_weekend

router = APIRouter(prefix="/data", tags=["Data"])

Db = Annotated[Session, Depends(get_db)]
MASTER_WRITE = [Depends(require_permission(Perm.MASTER_DATA_WRITE))]


class CalendarHolidayRead(BaseModel):
    holiday_date: date
    holiday_name: str
    is_national: bool = Field(
        description="Libur nasional atau cuti bersama; false berarti perayaan, bukan hari libur"
    )
    is_weekend: bool
    recorded_name: str | None = Field(description="Nama di D-11 bila tanggal ini sudah tercatat")


class HolidayBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    holidays: list[HolidayCreate] = Field(min_length=1, max_length=100)


class HolidayBatchResult(BaseModel):
    added: int
    skipped: int = Field(description="Tanggal yang sudah tercatat; nama lamanya tidak diubah")


@router.get(
    "/holidays/calendar",
    dependencies=MASTER_WRITE,
    response_model=list[CalendarHolidayRead],
    responses={
        502: {"description": "Google Calendar gagal dihubungi atau menolak permintaan"},
        503: {"description": "GOOGLE_CALENDAR_API_KEY belum diisi"},
    },
    summary="Tinjau hari libur satu tahun dari Google Calendar",
)
def preview_calendar(
    db: Db, year: Annotated[int, Query(ge=2000, le=2100)]
) -> list[CalendarHolidayRead]:
    """Belum menyimpan apa pun. Simpan yang dipilih lewat POST /data/holidays/batch."""
    try:
        found = fetch_holidays(year)
    except CalendarNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except CalendarError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    recorded = dict(
        db.execute(
            select(Holiday.holiday_date, Holiday.holiday_name).where(
                Holiday.holiday_date.between(date(year, 1, 1), date(year, 12, 31))
            )
        )
        .tuples()
        .all()
    )
    return [
        CalendarHolidayRead(
            holiday_date=item.day,
            holiday_name=item.name,
            is_national=item.is_national,
            is_weekend=is_weekend(item.day),
            recorded_name=recorded.get(item.day),
        )
        for item in found
    ]


@router.post(
    "/holidays/batch",
    dependencies=MASTER_WRITE,
    response_model=HolidayBatchResult,
    summary="Simpan beberapa hari libur sekaligus",
)
def add_holidays(db: Db, payload: HolidayBatch) -> HolidayBatchResult:
    """Tanggal yang sudah tercatat dilewati, jadi isian manual tidak tertimpa."""
    rows = {item.holiday_date: item.model_dump() for item in payload.holidays}
    added = db.scalars(
        insert(Holiday)
        .values(list(rows.values()))
        .on_conflict_do_nothing(index_elements=[Holiday.holiday_date])
        .returning(Holiday.holiday_date)
    ).all()
    db.commit()
    return HolidayBatchResult(added=len(added), skipped=len(payload.holidays) - len(added))
