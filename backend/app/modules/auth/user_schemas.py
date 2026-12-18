"""Skema API kelola akun pengguna oleh Admin IT (DIG-243)."""

import re
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.modules.auth.models import USERNAME_PATTERN

MIN_PASSWORD_LENGTH = 8


def _username_format(value: str) -> str:
    # Dicek setelah spasi dibuang dan huruf dikecilkan, sama seperti CLI create_user.
    if not re.match(USERNAME_PATTERN, value):
        raise ValueError("Username 3-50 karakter: huruf kecil, angka, titik, _ atau -")
    return value


NewUsername = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=50),
    AfterValidator(_username_format),
]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
# Batas atas sama dengan login: mencegah request raksasa membebani scrypt.
NewPassword = Annotated[str, StringConstraints(min_length=MIN_PASSWORD_LENGTH, max_length=256)]
ResourceId = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1)]


def _unique_roles(roles: list[str]) -> list[str]:
    return sorted(set(roles))


class UserAccount(BaseModel):
    """Akun di daftar Kelola user. Hash password tidak pernah ikut."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    username: str
    full_name: str
    resource_id: str | None
    resource_name: str | None = None
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None
    roles: list[str] = Field(default_factory=list)


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: NewUsername
    full_name: FullName
    password: NewPassword
    resource_id: ResourceId | None = None
    roles: list[str] = Field(default_factory=list)

    _roles = field_validator("roles")(_unique_roles)


class UserUpdate(BaseModel):
    """Kolom yang tidak dikirim tidak diubah. `resource_id: null` melepas tautan anggota."""

    model_config = ConfigDict(extra="forbid")

    full_name: FullName | None = None
    resource_id: ResourceId | None = None
    roles: list[str] | None = None
    is_active: bool | None = None

    @field_validator("roles")
    @classmethod
    def unique_roles(cls, roles: list[str] | None) -> list[str] | None:
        return None if roles is None else _unique_roles(roles)

    @field_validator("full_name", "is_active")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("Tidak boleh kosong")
        return value


class PasswordReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: NewPassword


class RoleOption(BaseModel):
    role_code: str
    role_name: str
    description: str


class ResourceOption(BaseModel):
    resource_id: str
    resource_name: str
    linked_username: str | None = Field(
        default=None, description="Akun yang sudah tertaut ke anggota ini, bila ada"
    )


class UserOptions(BaseModel):
    """Pilihan form. Admin IT tidak punya master_data:read, jadi daftar anggota ikut di sini."""

    roles: list[RoleOption]
    resources: list[ResourceOption]
    min_password_length: int = MIN_PASSWORD_LENGTH
