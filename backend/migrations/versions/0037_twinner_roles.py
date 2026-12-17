"""Role twinner_reader dan hak jc_app di schema twinner

Jira: DIG-191 (story DIG-44). Sesuai docs/DATA_CONTRACT.md bagian 4:
- `twinner_reader` hanya boleh membaca final sources D-01 s.d. D-11 (bagian 3) dan objek
  bagian 7.1. Hak diberikan per objek, bukan lewat default privileges, sehingga tabel internal
  J&C (bagian 7.2, termasuk akun aplikasi dan jejak audit) dan tabel baru tetap tertutup
  sampai dicantumkan di kontrak.
- Sejak modul simulasi, evaluasi, dan DSS tWinner berjalan di backend yang sama (PR #72),
  aplikasi menulis ke tabel schema `twinner`. `jc_app` diberi baca-tulis data di sana, tetapi
  tetap tanpa CREATE, sehingga struktur schema `twinner` hanya berubah lewat migrasi.

twinner_reader dibuat NOLOGIN tanpa password, sama seperti jc_app di migrasi 0014. Login dan
password diberi admin basis data di luar repository (docs/DATABASE_ROLES.md).

Revision ID: 0037
Revises: 0036
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0037"
down_revision: Union[str, Sequence[str], None] = "0036"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

READER = "twinner_reader"
DML = "SELECT, INSERT, UPDATE, DELETE"

# DATA_CONTRACT bagian 3 (D-01 s.d. D-11) dan bagian 7.1.
FINAL_SOURCES = (
    "projects",
    "resources",
    "roles",
    "complexity_levels",
    "tasks",
    "task_dependencies",
    "assignments",
    "workload_items",
    "availability",
    "change_events",
    "holidays",
)
SECTION_7_1 = ("resource_load_index", "resource_skills", "change_event_details")
READABLE = FINAL_SOURCES + SECTION_7_1


def _on_database(statement: str) -> str:
    """GRANT/REVOKE pada basis data saat ini, apa pun namanya (dev, test, staging)."""
    return f"DO $$ BEGIN EXECUTE format('{statement}', current_database()); END $$;"


def upgrade() -> None:
    # Role berlaku untuk seluruh cluster, jadi bisa sudah ada dari basis data lain.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{READER}') THEN
                CREATE ROLE {READER} NOLOGIN;
            END IF;
        END
        $$;
        """
    )
    op.execute(_on_database(f"GRANT CONNECT ON DATABASE %I TO {READER}"))
    op.execute(f"GRANT USAGE ON SCHEMA public TO {READER}")
    op.execute(f"GRANT SELECT ON {', '.join(READABLE)} TO {READER}")

    # Modul tWinner di backend bersama: baca-tulis data, tanpa DDL.
    op.execute("GRANT USAGE ON SCHEMA twinner TO jc_app")
    op.execute(f"GRANT {DML} ON ALL TABLES IN SCHEMA twinner TO jc_app")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA twinner TO jc_app")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA twinner GRANT {DML} ON TABLES TO jc_app")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA twinner GRANT USAGE, SELECT ON SEQUENCES TO jc_app"
    )


def downgrade() -> None:
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA twinner REVOKE {DML} ON TABLES FROM jc_app")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA twinner REVOKE USAGE, SELECT ON SEQUENCES FROM jc_app"
    )
    op.execute("REVOKE ALL ON ALL SEQUENCES IN SCHEMA twinner FROM jc_app")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA twinner FROM jc_app")
    op.execute("REVOKE ALL ON SCHEMA twinner FROM jc_app")

    op.execute(f"REVOKE ALL ON {', '.join(READABLE)} FROM {READER}")
    op.execute(f"REVOKE ALL ON SCHEMA public FROM {READER}")
    op.execute(_on_database(f"REVOKE ALL ON DATABASE %I FROM {READER}"))
    # Role sengaja tidak di-drop, alasannya sama dengan jc_app di migrasi 0014: role berlaku
    # untuk seluruh server PostgreSQL dan bisa masih punya hak di basis data lain.
