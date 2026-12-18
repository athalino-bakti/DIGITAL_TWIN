"""Endpoint kelola akun pengguna oleh Admin IT (DIG-243). Semua butuh izin `user:manage`."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth import user_admin
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import AppUser
from app.modules.auth.permissions import Perm
from app.modules.auth.user_schemas import (
    PasswordReset,
    UserAccount,
    UserCreate,
    UserOptions,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["Kelola user"])

Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[AppUser, Depends(require_permission(Perm.USER_MANAGE))]

RESPONSES = {
    status.HTTP_401_UNAUTHORIZED: {"description": "Belum login atau token tidak sah"},
    status.HTTP_403_FORBIDDEN: {"description": "Tidak punya izin user:manage"},
}


def _raise(error: user_admin.UserAdminError) -> None:
    detail = (
        [{"loc": ["body", error.field], "msg": error.message, "type": "value_error"}]
        if error.field
        else error.message
    )
    headers = {"Retry-After": "5"} if error.status == 503 else None
    raise HTTPException(error.status, detail=detail, headers=headers) from error


@router.get("", response_model=list[UserAccount], responses=RESPONSES, summary="Daftar akun")
def list_users(db: Db, _: Admin) -> list[UserAccount]:
    return user_admin.list_users(db)


@router.get(
    "/options", response_model=UserOptions, responses=RESPONSES, summary="Pilihan role dan anggota"
)
def user_options(db: Db, _: Admin) -> UserOptions:
    return user_admin.options(db)


@router.post(
    "",
    response_model=UserAccount,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPONSES, status.HTTP_409_CONFLICT: {"description": "Username sudah dipakai"}},
    summary="Buat akun",
)
def create_user(db: Db, admin: Admin, payload: UserCreate) -> UserAccount:
    try:
        return user_admin.create_user(db, payload, admin)
    except user_admin.UserAdminError as error:
        _raise(error)


@router.patch(
    "/{user_id}",
    response_model=UserAccount,
    responses={
        **RESPONSES,
        status.HTTP_404_NOT_FOUND: {"description": "Akun tidak ditemukan"},
        status.HTTP_409_CONFLICT: {"description": "Menonaktifkan atau melepas admin diri sendiri"},
    },
    summary="Ubah nama, tautan anggota, role, atau status aktif",
)
def update_user(db: Db, admin: Admin, user_id: int, payload: UserUpdate) -> UserAccount:
    try:
        return user_admin.update_user(db, user_id, payload, admin)
    except user_admin.UserAdminError as error:
        _raise(error)


@router.post(
    "/{user_id}/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**RESPONSES, status.HTTP_404_NOT_FOUND: {"description": "Akun tidak ditemukan"}},
    summary="Reset password",
)
def reset_password(db: Db, admin: Admin, user_id: int, payload: PasswordReset) -> Response:
    """Password baru langsung berlaku. Token yang sudah terbit tetap sah sampai kedaluwarsa."""
    try:
        user_admin.reset_password(db, user_id, payload, admin)
    except user_admin.UserAdminError as error:
        _raise(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
