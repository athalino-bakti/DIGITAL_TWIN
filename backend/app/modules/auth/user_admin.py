"""Kelola akun pengguna oleh Admin IT (DIG-243).

Aturan yang dijaga di sini, bukan hanya di frontend:
- admin tidak bisa menonaktifkan akunnya sendiri atau melepas `user:manage` dari dirinya,
  supaya selalu ada minimal satu akun yang bisa mengelola akun lain;
- hash password tidak pernah dikembalikan maupun dicatat di `audit_log`;
- setiap perubahan dicatat di `audit_log` dalam transaksi yang sama.
"""

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.auth import security
from app.modules.auth.models import AppUser
from app.modules.auth.permissions import Perm
from app.modules.auth.rbac_models import AppRole, RolePermission, UserAppRole
from app.modules.auth.user_schemas import (
    PasswordReset,
    ResourceOption,
    RoleOption,
    UserAccount,
    UserCreate,
    UserOptions,
    UserUpdate,
)
from app.modules.data.audit import record_audit
from app.modules.data.models import Resource

ENTITY = "app_user"


class UserAdminError(Exception):
    """Permintaan ditolak karena aturan kelola akun. `field` menunjuk kolom yang salah."""

    def __init__(self, status: int, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.field = field


def _roles_of(db: Session, user_id: int) -> list[str]:
    return list(
        db.scalars(
            select(UserAppRole.role_code)
            .where(UserAppRole.user_id == user_id)
            .order_by(UserAppRole.role_code)
        )
    )


def _account(db: Session, user: AppUser) -> UserAccount:
    data = UserAccount.model_validate(user)
    data.roles = _roles_of(db, user.user_id)
    if user.resource_id:
        data.resource_name = db.scalar(
            select(Resource.resource_name).where(Resource.resource_id == user.resource_id)
        )
    return data


def _snapshot(user: AppUser, roles: list[str]) -> dict:
    """Isi audit: tanpa hash password."""
    return {
        "username": user.username,
        "full_name": user.full_name,
        "resource_id": user.resource_id,
        "is_active": user.is_active,
        "roles": ", ".join(roles),
    }


def _check_roles(db: Session, roles: list[str]) -> None:
    known = set(db.scalars(select(AppRole.role_code)))
    unknown = sorted(set(roles) - known)
    if unknown:
        raise UserAdminError(422, f"Role tidak dikenal: {', '.join(unknown)}", "roles")


def _check_resource(db: Session, resource_id: str | None) -> None:
    if resource_id is not None and db.get(Resource, resource_id) is None:
        raise UserAdminError(422, f"Anggota {resource_id} tidak ditemukan", "resource_id")


def _grants_user_manage(db: Session, roles: list[str]) -> bool:
    if not roles:
        return False
    return (
        db.scalar(
            select(RolePermission.role_code)
            .where(
                RolePermission.role_code.in_(roles),
                RolePermission.permission_code == Perm.USER_MANAGE.value,
            )
            .limit(1)
        )
        is not None
    )


def _get(db: Session, user_id: int, *, lock: bool = False) -> AppUser:
    query = select(AppUser).where(AppUser.user_id == user_id)
    if lock:
        query = query.with_for_update()
    user = db.scalar(query)
    if user is None:
        raise UserAdminError(404, "Akun tidak ditemukan")
    return user


def _hash(password: str) -> str:
    try:
        return security.hash_password(password)
    except security.HashBusyError as exc:
        raise UserAdminError(503, "Server sedang sibuk, coba lagi sebentar lagi") from exc


def options(db: Session) -> UserOptions:
    roles = db.scalars(select(AppRole).order_by(AppRole.role_code))
    resources = db.execute(
        select(Resource.resource_id, Resource.resource_name).order_by(Resource.resource_id)
    )
    return UserOptions(
        roles=[
            RoleOption(role_code=r.role_code, role_name=r.role_name, description=r.description)
            for r in roles
        ],
        resources=[ResourceOption(resource_id=rid, resource_name=name) for rid, name in resources],
    )


def list_users(db: Session) -> list[UserAccount]:
    users = db.scalars(select(AppUser).order_by(AppUser.username))
    return [_account(db, user) for user in users]


def create_user(db: Session, payload: UserCreate, actor: AppUser) -> UserAccount:
    if db.scalar(select(AppUser.user_id).where(AppUser.username == payload.username)):
        raise UserAdminError(409, f"Username {payload.username} sudah dipakai", "username")
    _check_roles(db, payload.roles)
    _check_resource(db, payload.resource_id)

    user = AppUser(
        username=payload.username,
        full_name=payload.full_name,
        password_hash=_hash(payload.password),
        resource_id=payload.resource_id,
    )
    db.add(user)
    db.flush()
    for code in payload.roles:
        db.add(UserAppRole(user_id=user.user_id, role_code=code))
    db.flush()
    db.refresh(user)
    record_audit(
        db,
        action="insert",
        entity=ENTITY,
        entity_id=str(user.user_id),
        source="form",
        actor=actor,
        after=_snapshot(user, payload.roles),
    )
    db.commit()
    return _account(db, user)


def update_user(db: Session, user_id: int, payload: UserUpdate, actor: AppUser) -> UserAccount:
    user = _get(db, user_id, lock=True)
    old_roles = _roles_of(db, user.user_id)
    before = _snapshot(user, old_roles)
    changes = payload.model_dump(exclude_unset=True)
    self_edit = user.user_id == actor.user_id

    if "is_active" in changes and not changes["is_active"] and self_edit:
        raise UserAdminError(409, "Akun sendiri tidak bisa dinonaktifkan", "is_active")
    new_roles = changes.get("roles", old_roles)
    if "roles" in changes:
        _check_roles(db, new_roles)
        if self_edit and not _grants_user_manage(db, new_roles):
            raise UserAdminError(
                409, "Role pengelola akun tidak bisa dilepas dari akun sendiri", "roles"
            )
    if "resource_id" in changes:
        _check_resource(db, changes["resource_id"])

    for key in ("full_name", "resource_id", "is_active"):
        if key in changes:
            setattr(user, key, changes[key])
    if "roles" in changes and new_roles != old_roles:
        db.execute(delete(UserAppRole).where(UserAppRole.user_id == user.user_id))
        for code in new_roles:
            db.add(UserAppRole(user_id=user.user_id, role_code=code))
    db.flush()
    record_audit(
        db,
        action="update",
        entity=ENTITY,
        entity_id=str(user.user_id),
        source="form",
        actor=actor,
        before=before,
        after=_snapshot(user, new_roles),
    )
    db.commit()
    return _account(db, user)


def reset_password(db: Session, user_id: int, payload: PasswordReset, actor: AppUser) -> None:
    user = _get(db, user_id, lock=True)
    user.password_hash = _hash(payload.password)
    record_audit(
        db,
        action="update",
        entity=ENTITY,
        entity_id=str(user.user_id),
        source="form",
        actor=actor,
        # Yang dicatat hanya waktu reset; hash lama maupun baru tidak disimpan.
        before={"password_reset_at": None},
        after={"password_reset_at": datetime.now(UTC)},
        note="Password direset oleh Admin IT",
    )
    db.commit()
