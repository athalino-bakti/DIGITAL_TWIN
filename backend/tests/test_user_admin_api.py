"""DIG-243: kelola akun pengguna oleh Admin IT, terhadap PostgreSQL sungguhan.

Pengguna fixture `client` memegang semua role, termasuk admin_it. Akses per role (403 untuk
role lain) dijaga test_access_matrix.py.
"""

from datetime import date

import pytest
from sqlalchemy import select, text

from app.modules.auth import security, user_admin
from app.modules.auth.models import AppUser
from app.modules.auth.rbac_models import UserAppRole
from app.modules.auth.user_schemas import UserUpdate
from app.modules.data.audit_models import AuditLog
from app.modules.data.models import Resource
from tests.conftest import REQUIRES_DB, error_fields, make_token

pytestmark = REQUIRES_DB

PASSWORD = "awal-puti-2026"


def me(client) -> dict:
    return client.get("/api/v1/auth/me").json()


def create(client, **override) -> dict:
    payload = {
        "username": "tw.rasya",
        "full_name": "Rasya tWinner",
        "password": PASSWORD,
        "roles": ["system_analyst"],
        **override,
    }
    response = client.post("/api/v1/users", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def audit_rows(db, user_id: int) -> list[AuditLog]:
    db.expire_all()
    return list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.entity == "app_user", AuditLog.entity_id == str(user_id))
            .order_by(AuditLog.audit_id)
        )
    )


def add_resource(db, resource_id: str = "RES-001", name: str = "Davi") -> str:
    db.add(
        Resource(
            resource_id=resource_id,
            resource_name=name,
            primary_role_id="ROLE-BE",
            secondary_role_ids=None,
            cross_role_capable=False,
            join_date=date(2024, 1, 1),
            seniority="mid",
        )
    )
    db.commit()
    return resource_id


# --- membuat akun ----------------------------------------------------------------------


def test_create_user_then_login_with_assigned_roles(client):
    account = create(client, username="  TW.Rasya ")
    assert account["username"] == "tw.rasya"
    assert account["roles"] == ["system_analyst"]
    assert account["is_active"] is True
    assert "password" not in account and "password_hash" not in account

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "tw.rasya", "password": PASSWORD},
        headers={"Authorization": ""},
    )
    assert login.status_code == 200
    assert login.json()["user"]["roles"] == ["system_analyst"]


def test_list_never_contains_password_hash(client):
    create(client)
    listed = client.get("/api/v1/users").json()
    assert [u["username"] for u in listed] == ["penguji", "tw.rasya"]
    assert all("password_hash" not in u and "password" not in u for u in listed)


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"username": "ab"}, "username"),
        ({"username": "nama spasi"}, "username"),
        ({"password": "pendek"}, "password"),
        ({"full_name": "   "}, "full_name"),
        ({"roles": ["superadmin"]}, "roles"),
        ({"resource_id": "RES-404"}, "resource_id"),
    ],
)
def test_create_rejects_invalid_input(client, override, field):
    payload = {"username": "baru", "full_name": "Baru", "password": PASSWORD, **override}
    response = client.post("/api/v1/users", json=payload)
    assert response.status_code == 422, response.text
    assert field in error_fields(response)


def test_duplicate_username_is_409(client):
    create(client)
    response = client.post(
        "/api/v1/users",
        json={"username": "TW.RASYA", "full_name": "Lain", "password": PASSWORD},
    )
    assert response.status_code == 409
    assert "username" in error_fields(response)


def test_create_with_resource_link(client, db):
    resource_id = add_resource(db)
    account = create(client, resource_id="res-001", roles=["anggota_tim"])
    assert account["resource_id"] == resource_id
    assert account["resource_name"] == "Davi"


def test_create_is_audited_without_password(client, db):
    account = create(client)
    rows = audit_rows(db, account["user_id"])
    assert [r.action for r in rows] == ["insert"]
    assert rows[0].source == "form"
    assert rows[0].after["roles"] == "system_analyst"
    assert "password" not in str(rows[0].after)
    assert rows[0].actor_user_id == me(client)["user_id"]


# --- mengubah akun ---------------------------------------------------------------------


def test_update_roles_name_and_resource(client, db):
    resource_id = add_resource(db)
    account = create(client)
    response = client.patch(
        f"/api/v1/users/{account['user_id']}",
        json={
            "full_name": "Rasya Akbar",
            "roles": ["kaur_asman", "system_analyst", "kaur_asman"],
            "resource_id": resource_id,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["full_name"] == "Rasya Akbar"
    assert body["roles"] == ["kaur_asman", "system_analyst"]
    assert body["resource_id"] == resource_id

    # resource_id null melepas tautan; kolom yang tidak dikirim tetap.
    cleared = client.patch(f"/api/v1/users/{account['user_id']}", json={"resource_id": None})
    assert cleared.json()["resource_id"] is None
    assert cleared.json()["full_name"] == "Rasya Akbar"

    updates = [r for r in audit_rows(db, account["user_id"]) if r.action == "update"]
    assert updates[0].before["roles"] == "system_analyst"
    assert updates[0].after["roles"] == "kaur_asman, system_analyst"


def test_full_name_cannot_be_null(client):
    account = create(client)
    response = client.patch(f"/api/v1/users/{account['user_id']}", json={"full_name": None})
    assert response.status_code == 422


def test_deactivated_user_cannot_login_or_use_token(client, db):
    account = create(client)
    token = security.create_access_token(account["user_id"], account["username"])
    response = client.patch(f"/api/v1/users/{account['user_id']}", json={"is_active": False})
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "tw.rasya", "password": PASSWORD},
        headers={"Authorization": ""},
    )
    assert login.status_code == 401
    old_token = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert old_token.status_code == 401

    client.patch(f"/api/v1/users/{account['user_id']}", json={"is_active": True})
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "tw.rasya", "password": PASSWORD},
        headers={"Authorization": ""},
    )
    assert login.status_code == 200


def test_unknown_user_is_404(client):
    assert client.patch("/api/v1/users/999999", json={"full_name": "x"}).status_code == 404
    response = client.post("/api/v1/users/999999/password", json={"password": PASSWORD})
    assert response.status_code == 404


# --- pengaman akun sendiri --------------------------------------------------------------


def test_admin_cannot_deactivate_self(client):
    response = client.patch(f"/api/v1/users/{me(client)['user_id']}", json={"is_active": False})
    assert response.status_code == 409
    assert "is_active" in error_fields(response)


def test_admin_cannot_drop_own_user_manage(client):
    own = me(client)["user_id"]
    response = client.patch(f"/api/v1/users/{own}", json={"roles": ["kaur_asman"]})
    assert response.status_code == 409
    assert "roles" in error_fields(response)
    # Tetap boleh mengubah role sendiri selama admin_it tetap ada.
    kept = client.patch(f"/api/v1/users/{own}", json={"roles": ["admin_it", "kaur_asman"]})
    assert kept.status_code == 200
    assert kept.json()["roles"] == ["admin_it", "kaur_asman"]


def test_admin_can_remove_admin_role_from_another_admin(client):
    other = create(client, username="admin2", roles=["admin_it"])
    response = client.patch(f"/api/v1/users/{other['user_id']}", json={"roles": []})
    assert response.status_code == 200
    assert response.json()["roles"] == []


# --- reset password --------------------------------------------------------------------


def test_reset_password(client, db):
    account = create(client)
    old_hash = db.scalar(select(AppUser.password_hash).where(AppUser.username == "tw.rasya"))
    response = client.post(
        f"/api/v1/users/{account['user_id']}/password", json={"password": "baru-puti-2026"}
    )
    assert response.status_code == 204
    assert response.content == b""

    def login(password: str) -> int:
        return client.post(
            "/api/v1/auth/login",
            json={"username": "tw.rasya", "password": password},
            headers={"Authorization": ""},
        ).status_code

    assert login(PASSWORD) == 401
    assert login("baru-puti-2026") == 200

    rows = audit_rows(db, account["user_id"])
    reset = rows[-1]
    assert reset.action == "update"
    assert reset.note == "Password direset oleh Admin IT"
    assert old_hash not in str(reset.before) + str(reset.after)
    assert "scrypt" not in str(reset.before) + str(reset.after)


def test_reset_password_requires_minimum_length(client):
    account = create(client)
    response = client.post(
        f"/api/v1/users/{account['user_id']}/password", json={"password": "pendek"}
    )
    assert response.status_code == 422
    assert "password" in error_fields(response)


# --- pilihan form dan izin --------------------------------------------------------------


def test_options_list_roles_and_resources(client, db):
    add_resource(db)
    options = client.get("/api/v1/users/options").json()
    assert {r["role_code"] for r in options["roles"]} == {
        "admin_data",
        "admin_it",
        "anggota_tim",
        "kaur_asman",
        "system_analyst",
    }
    assert options["resources"] == [
        {"resource_id": "RES-001", "resource_name": "Davi", "linked_username": None}
    ]
    create(client, resource_id="RES-001")
    linked = client.get("/api/v1/users/options").json()["resources"][0]
    assert linked["linked_username"] == "tw.rasya"
    assert options["min_password_length"] == 8


@pytest.mark.parametrize("role", ["kaur_asman", "system_analyst", "anggota_tim", "admin_data"])
def test_other_roles_are_forbidden(client, db, role):
    token = make_token(db, f"bukan-admin-{role.replace('_', '-')}", [role])
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/users", headers=headers).status_code == 403
    response = client.post(
        "/api/v1/users",
        json={"username": "x-baru", "full_name": "X", "password": PASSWORD},
        headers=headers,
    )
    assert response.status_code == 403


def test_admin_it_alone_can_manage(client, db):
    token = make_token(db, "admin-it", ["admin_it"])
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post(
        "/api/v1/users",
        json={"username": "dari-admin", "full_name": "Dari Admin", "password": PASSWORD},
        headers=headers,
    )
    assert response.status_code == 201
    assert response.json()["roles"] == []


# --- tautan anggota dan Admin IT terakhir (review #79) -----------------------------------


def test_resource_already_linked_is_409_on_create(client, db):
    add_resource(db)
    create(client, resource_id="RES-001")
    response = client.post(
        "/api/v1/users",
        json={
            "username": "lain",
            "full_name": "Lain",
            "password": PASSWORD,
            "resource_id": "RES-001",
        },
    )
    assert response.status_code == 409
    assert "resource_id" in error_fields(response)
    assert "tw.rasya" in response.text


def test_resource_already_linked_is_409_on_update(client, db):
    add_resource(db)
    add_resource(db, "RES-002", "Sari")
    first = create(client, resource_id="RES-001")
    second = create(client, username="lain", resource_id="RES-002")
    response = client.patch(f"/api/v1/users/{second['user_id']}", json={"resource_id": "RES-001"})
    assert response.status_code == 409
    assert "resource_id" in error_fields(response)
    # Mengirim ulang tautan miliknya sendiri tetap boleh.
    same = client.patch(f"/api/v1/users/{first['user_id']}", json={"resource_id": "RES-001"})
    assert same.status_code == 200
    # Setelah tautan dilepas, anggota itu bisa dipakai akun lain.
    client.patch(f"/api/v1/users/{first['user_id']}", json={"resource_id": None})
    moved = client.patch(f"/api/v1/users/{second['user_id']}", json={"resource_id": "RES-001"})
    assert moved.status_code == 200


def test_member_role_requires_resource_link(client, db):
    response = client.post(
        "/api/v1/users",
        json={
            "username": "anggota",
            "full_name": "A",
            "password": PASSWORD,
            "roles": ["anggota_tim"],
        },
    )
    assert response.status_code == 422
    assert "resource_id" in error_fields(response)

    add_resource(db)
    account = create(client, username="anggota", roles=["anggota_tim"], resource_id="RES-001")
    unlinked = client.patch(f"/api/v1/users/{account['user_id']}", json={"resource_id": None})
    assert unlinked.status_code == 422
    plain = create(client, username="biasa", roles=["kaur_asman"])
    promoted = client.patch(f"/api/v1/users/{plain['user_id']}", json={"roles": ["anggota_tim"]})
    assert promoted.status_code == 422


def test_admin_from_another_account_can_be_removed_while_one_remains(client, db):
    token = make_token(db, "admin-dua", ["admin_it"])
    admin_dua = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()[
        "user_id"
    ]
    response = client.patch(f"/api/v1/users/{admin_dua}", json={"roles": ["kaur_asman"]})
    assert response.status_code == 200
    response = client.patch(f"/api/v1/users/{admin_dua}", json={"is_active": False})
    assert response.status_code == 200


@pytest.mark.parametrize("change", [{"roles": ["kaur_asman"]}, {"is_active": False}])
def test_last_active_admin_is_kept(client, db, change):
    """Lewat API, admin terakhir selalu akun sendiri (ditolak aturan akun sendiri). Aturan
    ini menjaga kasus dua admin saling melepas bersamaan: request kedua melihat sisa nol."""
    with db.begin():
        db.execute(text("UPDATE app_user SET is_active = false"))
    lone = AppUser(username="admin-terakhir", full_name="Admin", password_hash="x")
    db.add(lone)
    db.flush()
    db.add(UserAppRole(user_id=lone.user_id, role_code="admin_it"))
    actor = AppUser(username="pelaku", full_name="Pelaku", password_hash="x")
    db.add(actor)
    db.commit()

    with pytest.raises(user_admin.UserAdminError) as error:
        user_admin.update_user(db, lone.user_id, UserUpdate(**change), actor)
    assert error.value.status == 409
    assert "minimal satu Admin IT" in error.value.message
