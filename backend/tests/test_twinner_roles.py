"""DIG-191: role twinner_reader dan hak jc_app di schema twinner (migrasi 0037).

Diuji terhadap PostgreSQL sungguhan, ikut grup tes migrasi (`-m migration`) seperti
test_db_roles.py: butuh MIGRATION_TEST_DATABASE_URL berakhiran `_test` dan user yang boleh
membuat role.
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.exc import ProgrammingError

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_URL = os.getenv("MIGRATION_TEST_DATABASE_URL")

# DATA_CONTRACT bagian 3 dan 7.1.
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

pytestmark = [
    pytest.mark.migration,
    pytest.mark.skipif(not TEST_DB_URL, reason="MIGRATION_TEST_DATABASE_URL belum diisi"),
]


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


BEFORE = ScriptDirectory.from_config(alembic_config()).get_revision("0037").down_revision


def alembic(connection: Connection, action, target: str) -> None:
    config = alembic_config()
    config.attributes["connection"] = connection
    action(config, target)


@pytest.fixture(scope="module")
def engine() -> Engine:
    url = make_url(TEST_DB_URL)
    if not (url.database or "").endswith("_test"):
        pytest.fail(f"Nama database tes harus berakhiran '_test' (sekarang: {url.database!r})")
    test_engine = create_engine(url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def migrated(engine: Engine) -> Engine:
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA IF EXISTS twinner CASCADE"))
        connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        alembic(connection, command.upgrade, "head")
    return engine


def as_role(engine: Engine, role: str, sql: str) -> None:
    """Jalankan perintah sebagai role tertentu lalu batalkan (rollback)."""
    with engine.connect() as connection:
        with connection.begin() as transaction:
            connection.execute(text(f"SET LOCAL ROLE {role}"))
            connection.execute(text(sql))
            transaction.rollback()


def scalar(engine: Engine, sql: str, **params):
    with engine.connect() as connection:
        return connection.execute(text(sql), params).scalar()


def can(engine: Engine, role: str, obj: str, privilege: str) -> bool:
    return scalar(engine, "SELECT has_table_privilege(:r, :o, :p)", r=role, o=obj, p=privilege)


def public_relations(engine: Engine) -> set[str]:
    with engine.connect() as connection:
        return set(
            connection.execute(
                text(
                    "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
                    "UNION SELECT viewname FROM pg_views WHERE schemaname = 'public'"
                )
            ).scalars()
        )


# --- twinner_reader --------------------------------------------------------------------


def test_reader_role_exists_without_login_or_power(migrated):
    row = scalar(
        migrated,
        "SELECT rolcanlogin OR rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls "
        "FROM pg_roles WHERE rolname = 'twinner_reader'",
    )
    assert row is False, "twinner_reader harus NOLOGIN tanpa hak khusus"


def test_reader_can_select_contract_objects_only(migrated):
    for obj in FINAL_SOURCES + SECTION_7_1:
        assert can(migrated, "twinner_reader", f"public.{obj}", "SELECT"), obj
        for privilege in ("INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            assert not can(migrated, "twinner_reader", f"public.{obj}", privilege), (
                f"{obj}.{privilege}"
            )


def test_reader_cannot_see_internal_tables(migrated):
    allowed = set(FINAL_SOURCES + SECTION_7_1)
    internal = sorted(public_relations(migrated) - allowed)
    # Pastikan yang paling sensitif ikut diperiksa: akun aplikasi, jejak audit, alias identitas.
    for table in ("app_user", "audit_log", "resource_alias", "rli_snapshot"):
        assert table in internal, table
    readable = [t for t in internal if can(migrated, "twinner_reader", f"public.{t}", "SELECT")]
    assert readable == []


def test_reader_reads_rows_through_the_rli_view(migrated):
    as_role(
        migrated,
        "twinner_reader",
        "SELECT count(*) FROM projects; SELECT count(*) FROM resource_load_index",
    )
    with pytest.raises(ProgrammingError, match="permission denied"):
        as_role(migrated, "twinner_reader", "SELECT count(*) FROM rli_snapshot")


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO holidays (holiday_date, holiday_name) VALUES ('2026-12-25', 'Natal')",
        "UPDATE projects SET project_name = 'ubah'",
        "DELETE FROM holidays",
        "CREATE TABLE public.tabel_liar (id int)",
        "SELECT count(*) FROM audit_log",
    ],
)
def test_reader_cannot_write_or_read_beyond_contract(migrated, sql):
    with pytest.raises(ProgrammingError, match="permission denied"):
        as_role(migrated, "twinner_reader", sql)


def test_new_public_tables_stay_closed_to_reader(migrated):
    """Tabel baru baru terbuka setelah dicantumkan di kontrak dan diberi GRANT eksplisit."""
    with migrated.begin() as connection:
        connection.execute(text("CREATE TABLE public.uji_tabel_baru (id int)"))
    try:
        assert not can(migrated, "twinner_reader", "public.uji_tabel_baru", "SELECT")
    finally:
        with migrated.begin() as connection:
            connection.execute(text("DROP TABLE public.uji_tabel_baru"))


# --- jc_app di schema twinner ----------------------------------------------------------


def test_jc_app_can_write_twinner_data(migrated):
    as_role(
        migrated,
        "jc_app",
        "INSERT INTO twinner.baseline_snapshot (data_source, row_counts, checksum) "
        f"VALUES ('synthetic', '{{}}', '{'a' * 64}');"
        "UPDATE twinner.baseline_snapshot SET label = 'uji';"
        "SELECT count(*) FROM twinner.scenario;"
        "DELETE FROM twinner.baseline_snapshot",
    )


def test_new_twinner_tables_are_granted_to_jc_app(migrated):
    with migrated.begin() as connection:
        # Meniru migrasi tWinner berikutnya yang dijalankan role pemilik yang sama.
        connection.execute(
            text(
                "CREATE TABLE twinner.uji_migrasi_baru "
                "(id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, x int)"
            )
        )
    try:
        as_role(migrated, "jc_app", "INSERT INTO twinner.uji_migrasi_baru (x) VALUES (1)")
    finally:
        with migrated.begin() as connection:
            connection.execute(text("DROP TABLE twinner.uji_migrasi_baru"))


def test_jc_app_cannot_truncate_twinner(migrated):
    assert not can(migrated, "jc_app", "twinner.scenario", "TRUNCATE")


# --- downgrade -------------------------------------------------------------------------


def test_downgrade_revokes_and_upgrade_restores(migrated):
    with migrated.begin() as connection:
        alembic(connection, command.downgrade, BEFORE)
    try:
        assert not can(migrated, "twinner_reader", "public.projects", "SELECT")
        assert not can(migrated, "jc_app", "twinner.scenario", "SELECT")
        assert (
            scalar(migrated, "SELECT has_schema_privilege('jc_app', 'twinner', 'USAGE')") is False
        )
        # Hak jc_app di public tidak ikut tercabut.
        assert can(migrated, "jc_app", "public.holidays", "INSERT")
    finally:
        with migrated.begin() as connection:
            alembic(connection, command.upgrade, "head")
    assert can(migrated, "twinner_reader", "public.projects", "SELECT")
    assert can(migrated, "jc_app", "twinner.scenario", "INSERT")
