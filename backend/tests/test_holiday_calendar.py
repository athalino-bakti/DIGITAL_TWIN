"""DIG-236: hari libur dari Google Calendar. Bentuk acara mengikuti kalender libur Indonesia."""

from datetime import date

import httpx
import pytest

from app.integrations.google_calendar import client as calendar
from app.integrations.google_calendar.config import GoogleCalendarSettings
from app.modules.data import holiday_calendar_router
from tests.conftest import REQUIRES_DB

NATIONAL = "Hari libur nasional"
OBSERVANCE = "Perayaan\nUntuk menyembunyikan kalender perayaan, buka Setelan Google Kalender"


def event(day, name, description=NATIONAL, end=None, **extra) -> dict:
    stop = end or date.fromordinal(date.fromisoformat(day).toordinal() + 1).isoformat()
    return {
        "status": "confirmed",
        "summary": name,
        "description": description,
        "start": {"date": day},
        "end": {"date": stop},
        **extra,
    }


def settings(key="kunci-tes") -> GoogleCalendarSettings:
    return GoogleCalendarSettings(_env_file=None, api_key=key)


def test_national_holidays_and_observances_are_told_apart():
    found = calendar.parse_events(
        [
            event("2026-12-31", "Malam Tahun Baru", OBSERVANCE),
            event("2026-12-24", "Cuti Bersama Natal (Malam Natal)"),
        ],
        2026,
    )
    assert [(h.day, h.is_national) for h in found] == [
        (date(2026, 12, 24), True),
        (date(2026, 12, 31), False),
    ]


def test_end_date_is_exclusive_and_other_years_are_dropped():
    found = calendar.parse_events([event("2026-12-30", "Libur", end="2027-01-03")], 2026)
    assert [h.day for h in found] == [date(2026, 12, 30), date(2026, 12, 31)]


def test_same_day_events_become_one_row_with_national_first():
    found = calendar.parse_events(
        [
            event("2026-06-01", "Perayaan lokal", OBSERVANCE),
            event("2026-06-01", "Hari Lahir Pancasila"),
            event("2026-06-01", "Hari Raya Waisak"),
            event("2026-06-02", "Batal", status="cancelled"),
        ],
        2026,
    )
    assert found == [
        calendar.CalendarHoliday(date(2026, 6, 1), "Hari Lahir Pancasila / Hari Raya Waisak", True)
    ]


def test_fetch_follows_pages_and_keeps_the_key_out_of_the_url():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if "pageToken" in request.url.params:
            return httpx.Response(200, json={"items": [event("2026-12-25", "Hari Raya Natal")]})
        return httpx.Response(
            200, json={"items": [event("2026-01-01", "Hari Tahun Baru")], "nextPageToken": "p2"}
        )

    found = calendar.fetch_holidays(2026, settings(), httpx.MockTransport(handler))
    assert [h.name for h in found] == ["Hari Tahun Baru", "Hari Raya Natal"]
    assert len(seen) == 2
    assert all("kunci-tes" not in str(r.url) for r in seen)
    assert seen[0].headers["X-Goog-Api-Key"] == "kunci-tes"
    assert "id.indonesian%23holiday%40group.v.calendar.google.com" in str(seen[0].url)


@pytest.mark.parametrize("key", [None, "", "  "])
def test_missing_key_is_reported(key):
    with pytest.raises(calendar.CalendarNotConfiguredError):
        calendar.fetch_holidays(2026, settings(key))


@pytest.mark.parametrize("status", [400, 403, 404, 500])
def test_google_errors_are_translated(status):
    transport = httpx.MockTransport(lambda _: httpx.Response(status, json={}))
    with pytest.raises(calendar.CalendarError):
        calendar.fetch_holidays(2026, settings(), transport)


def test_connection_failure_is_translated():
    def handler(request):
        raise httpx.ConnectError("putus", request=request)

    with pytest.raises(calendar.CalendarError):
        calendar.fetch_holidays(2026, settings(), httpx.MockTransport(handler))


# --- API terhadap PostgreSQL ------------------------------------------------------------

BASE = "/api/v1/data/holidays"


@pytest.mark.db
@REQUIRES_DB[1]
def test_preview_then_save_keeps_manual_names(client, monkeypatch):
    client.post(BASE, json={"holiday_date": "2026-12-25", "holiday_name": "Natal (manual)"})
    monkeypatch.setattr(
        holiday_calendar_router,
        "fetch_holidays",
        lambda year: calendar.parse_events(
            [event("2026-12-24", "Cuti Bersama Natal"), event("2026-12-25", "Hari Raya Natal")],
            year,
        ),
    )
    preview = client.get(f"{BASE}/calendar", params={"year": 2026}).json()
    assert [(h["holiday_date"], h["recorded_name"]) for h in preview] == [
        ("2026-12-24", None),
        ("2026-12-25", "Natal (manual)"),
    ]
    assert len(client.get(BASE).json()) == 1  # tinjauan tidak menyimpan

    batch = [{k: h[k] for k in ("holiday_date", "holiday_name")} for h in preview]
    response = client.post(f"{BASE}/batch", json={"holidays": batch})
    assert response.json() == {"added": 1, "skipped": 1}
    assert [h["holiday_name"] for h in client.get(BASE).json()] == [
        "Cuti Bersama Natal",
        "Natal (manual)",
    ]


@pytest.mark.db
@REQUIRES_DB[1]
@pytest.mark.parametrize(
    ("error", "status"),
    [(calendar.CalendarNotConfiguredError("belum"), 503), (calendar.CalendarError("gagal"), 502)],
)
def test_calendar_failures_have_a_message(client, monkeypatch, error, status):
    def fail(year):
        raise error

    monkeypatch.setattr(holiday_calendar_router, "fetch_holidays", fail)
    response = client.get(f"{BASE}/calendar", params={"year": 2026})
    assert (response.status_code, response.json()["detail"]) == (status, str(error))
