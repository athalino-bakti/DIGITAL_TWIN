"""DIG-49: memuat data sintetis ke basis data staging."""

from datetime import date

import pytest
from sqlalchemy import text

from synthetic import load as loader
from synthetic.final_sources import final_source_rows
from synthetic.world import build_world
from tests.conftest import REQUIRES_DB

pytestmark = REQUIRES_DB
AS_OF = date(2026, 11, 6)


@pytest.fixture
def empty(session_factory):
    """D-01 sampai D-11 dan staging Trello kosong, roles dan complexity_levels tetap berisi
    seed migrasi.

    Semua di dalam satu transaksi yang di-rollback, jadi tes lain tidak terpengaruh."""
    session = session_factory()
    connection = session.connection()
    connection.execute(
        text(
            "TRUNCATE change_events, availability, workload_items, assignments,"
            " task_dependencies, tasks, resources, projects, holidays,"
            " staging_trello_action, trello_list_mapping, event_log, staging_commit CASCADE"
        )
    )
    yield connection
    session.rollback()
    session.close()


def counts(connection) -> dict[str, int]:
    return {
        name: connection.execute(text(f"SELECT count(*) FROM {name}")).scalar()
        for name in loader.LOAD_ORDER
    }


def test_loads_every_final_source_and_keeps_migration_seeds(empty):
    expected = {k: len(v) for k, v in final_source_rows(build_world(42, AS_OF)).items()}
    before = counts(empty)

    inserted = loader.load(empty, 42, AS_OF)

    after = counts(empty)
    for name in loader.LOAD_ORDER:
        if name in loader.SEEDED:
            # ID sintetis sama dengan seed migrasi 0005, jadi tidak ada yang ditimpa.
            assert inserted[name] == 0
            assert after[name] == before[name]
        else:
            assert after[name] == expected[name] == inserted[name]
    assert after["tasks"] == 136


def test_refuses_database_that_already_has_data(empty):
    loader.load(empty, 42, AS_OF)
    with pytest.raises(loader.NotEmptyError, match="projects 5 baris"):
        loader.load(empty, 7, AS_OF)


def scalar(connection, sql: str):
    return connection.execute(text(sql)).scalar()


def test_with_trello_fills_staging_mapping_and_event_log(empty):
    """--with-trello: Process Map punya data tanpa langkah manual (DIG-49, UAT-16)."""
    inserted = loader.load(empty, 7, date(2026, 12, 18), with_trello=True)

    assert inserted["tasks"] > 0
    assert inserted["staging_trello_action"] > 0
    assert inserted["staging_trello_action"] == scalar(
        empty, "SELECT count(*) FROM staging_trello_action"
    )
    assert scalar(empty, "SELECT count(*) FROM trello_list_mapping WHERE status IS NULL") == 0
    assert inserted["trello_list_mapping"] == len(loader.TRELLO_LIST_MAPPING)
    assert (
        scalar(empty, "SELECT phase FROM trello_list_mapping WHERE list_name = 'QA'") == "testing"
    )
    assert inserted["event_log"] > 0
    assert inserted["event_log"] == scalar(empty, "SELECT count(*) FROM event_log")
    # Setiap member papan punya alias trello ke resource yang dimuat.
    assert inserted["resource_alias"] == scalar(empty, "SELECT count(*) FROM resources")
    assert (
        scalar(
            empty,
            "SELECT count(*) FROM resource_alias a JOIN resources r USING (resource_id)"
            " WHERE a.source = 'trello'",
        )
        == inserted["resource_alias"]
    )
    # Setiap case event log menunjuk task yang dimuat.
    assert (
        scalar(
            empty,
            "SELECT count(*) FROM event_log e LEFT JOIN tasks t ON t.task_id = e.case_id"
            " WHERE t.task_id IS NULL",
        )
        == 0
    )


def test_with_trello_keeps_existing_list_mapping(empty):
    world = build_world(7, date(2026, 12, 18))
    loader.load(empty, 7, date(2026, 12, 18), with_trello=True)
    empty.execute(text("UPDATE trello_list_mapping SET status = 'done' WHERE list_name = 'QA'"))

    again = loader.load_trello(empty, world)

    assert again["staging_trello_action"] == 0
    assert again["trello_list_mapping"] == 0
    assert again["resource_alias"] == 0
    assert scalar(empty, "SELECT status FROM trello_list_mapping WHERE list_name = 'QA'") == "done"


def test_uat_leaves_gaps_for_the_mapping_scenarios(empty):
    """--uat (DIG-250): UAT-06 dan UAT-07 punya identitas dan list yang belum terpetakan,
    identitas commit tersedia, dan ada anggota yang cocok untuk UAT-10."""
    inserted = loader.load(empty, 42, AS_OF, uat=True)

    # UAT-07: hanya list QA yang belum dipetakan; event lain tetap terbentuk.
    assert (
        scalar(
            empty, "SELECT string_agg(list_name, ',') FROM trello_list_mapping WHERE status IS NULL"
        )
        == loader.UAT_UNMAPPED_LIST
    )
    assert scalar(empty, "SELECT count(*) FROM event_log WHERE activity = 'QA'") > 0
    # UAT-06: tepat satu identitas Trello dan semua identitas commit muncul di "Belum terpetakan",
    # identitas commit dengan surel tersamar.
    from sqlalchemy.orm import Session

    from app.modules.data.resource_alias_service import IdentitySource, list_unmapped

    session = Session(bind=empty, join_transaction_mode="create_savepoint")
    trello = list_unmapped(session, IdentitySource.TRELLO)
    git = list_unmapped(session, IdentitySource.TEAMGIT)
    session.close()
    assert inserted["resource_alias"] == scalar(empty, "SELECT count(*) FROM resources") - 1
    assert len(trello) == 1
    assert len(git) > 0 and all("***@" in item.alias for item in git)
    # UAT-06: commit sintetis di staging TeamGit, satu job teamgit sukses per repositori.
    assert inserted["staging_commit"] == scalar(empty, "SELECT count(*) FROM staging_commit") > 0
    assert scalar(empty, "SELECT count(DISTINCT repository) FROM staging_commit") == scalar(
        empty,
        "SELECT count(*) FROM import_job WHERE source = 'teamgit' AND status = 'succeeded'",
    )

    # UAT-10: anggota yang disarankan punya tombol Tandai terhambat dan Catat overrun.
    resource_id, active, late = loader.uat_member(empty, AS_OF)
    assert active > 0 and late > 0
    from types import SimpleNamespace

    from app.modules.data.my_task_service import list_my_tasks

    session = Session(bind=empty, join_transaction_mode="create_savepoint")
    mine = list_my_tasks(session, SimpleNamespace(resource_id=resource_id), AS_OF).tasks
    session.close()
    assert any(t.status in ("in_progress", "in_qa") for t in mine)
    assert any(t.is_past_plan for t in mine)

    # Aman diulang: tidak ada commit atau job ganda.
    again = loader.load_trello(empty, build_world(42, AS_OF), uat=True)
    assert again["staging_commit"] == 0
    assert again["resource_alias"] == 0


def test_without_trello_leaves_staging_empty(empty):
    inserted = loader.load(empty, 42, AS_OF)
    assert "event_log" not in inserted
    assert scalar(empty, "SELECT count(*) FROM staging_trello_action") == 0


@pytest.fixture
def fresh_settings():
    from app.core.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_refuses_production(monkeypatch, capsys, fresh_settings):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 48)
    assert loader.main([]) == 2
    assert "APP_ENV=production" in capsys.readouterr().err


def test_refuses_production_set_only_in_dotenv(monkeypatch, tmp_path, capsys, fresh_settings):
    """APP_ENV yang hanya ada di berkas .env juga dikenali (review #42)."""
    from app.core import config

    env_file = tmp_path / ".env"
    env_file.write_text(f"APP_ENV=production\nJWT_SECRET_KEY={'y' * 48}\n", encoding="utf-8")
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.setitem(config.Settings.model_config, "env_file", env_file)
    assert loader.main([]) == 2
    assert "APP_ENV=production" in capsys.readouterr().err


def test_uat_on_loaded_staging_reopens_the_gaps(empty):
    """--trello-only --uat pada staging yang sudah dimuat --with-trello: celah UAT dibuka lagi,
    tetapi pemetaan yang sudah diubah orang tidak disentuh."""
    world = build_world(7, date(2026, 12, 18))
    loader.load(empty, 7, date(2026, 12, 18), with_trello=True)
    assert scalar(empty, "SELECT count(*) FROM trello_list_mapping WHERE status IS NULL") == 0

    loader.load_trello(empty, world, uat=True)
    assert (
        scalar(
            empty, "SELECT string_agg(list_name, ',') FROM trello_list_mapping WHERE status IS NULL"
        )
        == loader.UAT_UNMAPPED_LIST
    )
    assert scalar(empty, "SELECT count(*) FROM resource_alias WHERE source = 'trello'") == (
        scalar(empty, "SELECT count(*) FROM resources") - 1
    )
    assert scalar(empty, "SELECT count(*) FROM staging_commit") > 0

    empty.execute(
        text(
            "UPDATE trello_list_mapping SET status = 'in_qa', phase = 'bugfix'"
            " WHERE list_name = 'QA'"
        )
    )
    loader.load_trello(empty, world, uat=True)
    assert scalar(empty, "SELECT phase FROM trello_list_mapping WHERE list_name = 'QA'") == "bugfix"


def test_uat_keeps_trello_alias_remapped_by_user(empty):
    """Review #95: alias member celah yang sudah dipetakan ulang pengguna ke resource lain tidak
    ikut dihapus oleh --trello-only --uat."""
    world = build_world(7, date(2026, 12, 18))
    loader.load(empty, 7, date(2026, 12, 18), with_trello=True)
    board = loader.trello_board(world)
    gap = next(m for m in board["members"] if m["username"] == loader.uat_unmapped_member(board))
    other = scalar(
        empty,
        "SELECT r.resource_id FROM resources r JOIN resource_alias a USING (resource_id)"
        f" WHERE a.source = 'trello' AND a.alias_key <> '{gap['id'].lower()}'"
        " ORDER BY r.resource_id LIMIT 1",
    )
    empty.execute(
        text(
            "UPDATE resource_alias SET resource_id = :rid"
            " WHERE source = 'trello' AND alias_key = :key"
        ),
        {"rid": other, "key": gap["id"].lower()},
    )

    loader.load_trello(empty, world, uat=True)

    assert (
        scalar(
            empty,
            "SELECT resource_id FROM resource_alias"
            f" WHERE source = 'trello' AND alias_key = '{gap['id'].lower()}'",
        )
        == other
    )
