"""Mengambil hari libur satu tahun dari kalender libur publik Google (DIG-236).

Kalender "Hari libur di Indonesia" memuat dua jenis acara, dibedakan dari deskripsinya:
- "Hari libur nasional": tanggal merah dan cuti bersama;
- "Perayaan ...": misalnya 1 Ramadan atau Malam Tahun Baru, bukan hari libur.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

import httpx

from app.integrations.google_calendar.config import (
    GoogleCalendarSettings,
    get_google_calendar_settings,
)

ONE_DAY = timedelta(days=1)
# Deskripsi kalender berbahasa Indonesia dan Inggris.
NATIONAL_PREFIXES = ("hari libur nasional", "public holiday")


class CalendarError(Exception):
    """Google Calendar tidak bisa dihubungi atau menolak permintaan."""


class CalendarNotConfiguredError(CalendarError):
    """GOOGLE_CALENDAR_API_KEY belum diisi."""


@dataclass(frozen=True)
class CalendarHoliday:
    day: date
    name: str
    is_national: bool


def parse_events(items: list[dict[str, Any]], year: int) -> list[CalendarHoliday]:
    """Satu baris per tanggal dalam `year`, urut tanggal.

    Tanggal akhir acara sehari penuh di Google bersifat eksklusif. Bila satu tanggal punya
    beberapa acara, libur nasional didahulukan dan nama yang sejenis digabung.
    """
    by_day: dict[date, list[tuple[str, bool]]] = {}
    for item in items:
        start = item.get("start", {}).get("date")
        end = item.get("end", {}).get("date")
        name = (item.get("summary") or "").strip()
        if item.get("status") == "cancelled" or not start or not name:
            continue
        first = date.fromisoformat(start)
        last = date.fromisoformat(end) - ONE_DAY if end else first
        description = (item.get("description") or "").strip().lower()
        national = description.startswith(NATIONAL_PREFIXES)
        day = first
        while day <= max(first, last):
            if day.year == year:
                by_day.setdefault(day, []).append((name, national))
            day += ONE_DAY

    result = []
    for day, events in sorted(by_day.items()):
        national = any(flag for _, flag in events)
        names = dict.fromkeys(name for name, flag in events if flag == national)
        result.append(CalendarHoliday(day, " / ".join(names)[:200], national))
    return result


def fetch_holidays(
    year: int,
    settings: GoogleCalendarSettings | None = None,
    transport: httpx.BaseTransport | None = None,
) -> list[CalendarHoliday]:
    settings = settings or get_google_calendar_settings()
    key = settings.api_key.get_secret_value().strip() if settings.api_key else ""
    if not key:
        raise CalendarNotConfiguredError(
            "Google Calendar belum dikonfigurasi. Isi GOOGLE_CALENDAR_API_KEY di server."
        )
    url = f"{settings.api_base_url}/calendars/{quote(settings.holiday_id, safe='')}/events"
    params = {
        "timeMin": f"{year}-01-01T00:00:00+07:00",
        "timeMax": f"{year + 1}-01-01T00:00:00+07:00",
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": "250",
    }
    items: list[dict[str, Any]] = []
    # Kunci dikirim lewat header supaya tidak tercatat di log URL (docs/SECRETS.md).
    with httpx.Client(timeout=10.0, transport=transport, headers={"X-Goog-Api-Key": key}) as http:
        while True:
            try:
                response = http.get(url, params=params)
            except httpx.TransportError as exc:
                raise CalendarError("Google Calendar tidak bisa dihubungi. Coba lagi.") from exc
            if response.status_code in (400, 401, 403):
                raise CalendarError(
                    "Google Calendar menolak kunci API. Periksa kunci, kuota, dan pastikan "
                    "Google Calendar API sudah diaktifkan."
                )
            if response.status_code != 200:
                raise CalendarError(f"Google Calendar membalas status {response.status_code}.")
            try:
                body = response.json()
                items.extend(body.get("items", []))
                token = body.get("nextPageToken")
                if not token:
                    return parse_events(items, year)
            except (ValueError, AttributeError, TypeError) as exc:
                raise CalendarError("Respons Google Calendar tidak bisa dibaca.") from exc
            params["pageToken"] = token
