from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.secrets import secrets_dir


class GoogleCalendarSettings(BaseSettings):
    """Kunci API dan kalender libur, dibaca dari .env, environment, atau `SECRETS_DIR`.

    Kalender libur Google bersifat publik, jadi cukup kunci API tanpa login pengguna.
    """

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        env_prefix="GOOGLE_CALENDAR_",
        extra="ignore",
    )

    api_key: SecretStr | None = None
    holiday_id: str = "id.indonesian#holiday@group.v.calendar.google.com"
    api_base_url: str = "https://www.googleapis.com/calendar/v3"


@lru_cache
def get_google_calendar_settings() -> GoogleCalendarSettings:
    return GoogleCalendarSettings(_secrets_dir=secrets_dir())
