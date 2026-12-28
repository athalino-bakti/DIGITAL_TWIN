"""Isi basis data dengan final sources sintetis, untuk staging (DIG-49).

Dari folder backend, dengan DATABASE_URL ke basis data yang sudah `alembic upgrade head`:
    python -m synthetic.load --seed 42 --as-of 2026-11-06

AC DIG-49: data di staging hanya data sintetis. Karena itu perintah ini:
- hanya mengisi basis data yang D-01 sampai D-11-nya masih kosong; `roles` dan
  `complexity_levels` boleh sudah berisi seed migrasi 0005, yang ID-nya sama dan dipertahankan;
- menolak berjalan bila APP_ENV=production;
- mengisi semua tabel dalam satu transaksi: gagal di tengah jalan berarti tidak ada yang masuk.

Data dibangun langsung dari generator (`synthetic.world`), sama persis dengan isi CSV dari
`python -m synthetic` pada seed dan tanggal acuan yang sama.

Dengan `--with-trello`, ekspor papan Trello sintetis dari dunia yang sama ikut dimasukkan ke
staging (`staging_trello_action`), list papan dipetakan ke status dan phase, lalu `event_log`
dibangun ulang. Tanpa ini tab Process Map kosong, karena Process Map membaca event log dari
riwayat Trello. Pemetaan list yang sudah diisi tidak ditimpa. Member papan juga dipetakan ke
anggota tim di `resource_alias` (sumber trello), sehingga `org:resource` di event log terisi
(DIG-246). Alias yang sudah ada tidak ditimpa.

Bila final sources sudah terisi lebih dulu (misalnya lewat `setup-server.sh --start`), pakai
`--trello-only` dengan seed dan tanggal acuan yang sama seperti saat final sources dimuat.

Dengan `--uat` (sekaligus `--with-trello`, juga bisa dengan `--trello-only` untuk staging yang
sudah terisi), data disiapkan untuk skenario UAT di docs/UAT.md
(DIG-250): satu member papan dan list "QA" sengaja dibiarkan belum terpetakan (UAT-06, UAT-07),
riwayat commit sintetis ikut dimuat ke staging TeamGit sehingga identitas commit tampil dengan
surel tersamar (UAT-06), dan perintah mencetak anggota yang cocok untuk akun `uat_anggota`:
punya task Dikerjakan atau Dalam QA dan task yang lewat rencana (UAT-10).
"""

import argparse
import sys
from datetime import date

from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from synthetic.final_sources import final_source_rows
from synthetic.raw_sources import TRELLO_LISTS, format_git_log, git_commits, trello_board
from synthetic.world import World, build_world

# --uat: dibiarkan belum terpetakan supaya UAT-06 dan UAT-07 punya sesuatu untuk dipetakan.
UAT_UNMAPPED_LIST = "QA"

# Urutan isi mengikuti foreign key.
LOAD_ORDER = (
    "roles",
    "complexity_levels",
    "holidays",
    "projects",
    "resources",
    "tasks",
    "task_dependencies",
    "assignments",
    "workload_items",
    "availability",
    "change_events",
)
# Status dan phase untuk list papan Trello sintetis (lihat `raw_sources.trello_board`).
TRELLO_LIST_MAPPING = {
    "Backlog": ("not_started", None),
    "To Do": ("not_started", None),
    "In Progress": ("in_progress", None),
    "Blocked": ("blocked", None),
    "Hold": ("on_hold", None),
    "QA": ("in_qa", "testing"),
    "Done": ("done", None),
}
assert set(TRELLO_LIST_MAPPING) == set(TRELLO_LISTS)

# Tabel referensi yang sudah diisi migrasi 0005; baris yang ID-nya sudah ada tidak ditimpa.
SEEDED = {"roles": "role_id", "complexity_levels": "complexity_id"}


class NotEmptyError(Exception):
    pass


def load(
    connection: Connection,
    seed: int,
    as_of: date,
    with_trello: bool = False,
    uat: bool = False,
) -> dict[str, int]:
    """Masukkan final sources sintetis; kembalikan jumlah baris baru per tabel."""
    import app.modules.data.models  # noqa: F401  (mendaftarkan tabel ke metadata)
    from app.db.base import Base

    tables = Base.metadata.tables
    filled = {
        name: connection.scalar(select(func.count()).select_from(tables[name]))
        for name in LOAD_ORDER
        if name not in SEEDED
    }
    filled = {name: count for name, count in filled.items() if count}
    if filled:
        detail = ", ".join(f"{name} {count} baris" for name, count in filled.items())
        raise NotEmptyError(
            f"basis data sudah berisi data ({detail}); hanya untuk basis data kosong"
        )

    world = build_world(seed, as_of)
    rows = final_source_rows(world)
    inserted: dict[str, int] = {}
    for name in LOAD_ORDER:
        table = tables[name]
        batch = rows[name]
        if name in SEEDED:
            key = SEEDED[name]
            present = set(connection.scalars(select(table.c[key])))
            batch = [row for row in batch if row[key] not in present]
        if batch:
            connection.execute(insert(table), batch)
        inserted[name] = len(batch)
    if with_trello or uat:
        inserted.update(load_trello(connection, world, uat=uat))
    return inserted


def uat_unmapped_member(board: dict) -> str:
    """Username member yang dibiarkan tanpa alias pada --uat: yang terakhir menurut abjad di
    antara member yang tercatat sebagai pelaku action, supaya muncul di tab Alias identitas."""
    actors = {a["idMemberCreator"] for a in board["actions"]}
    return max(m["username"] for m in board["members"] if m["id"] in actors)


def trello_alias_rows(world: World, board: dict, uat: bool = False) -> list[dict[str, str]]:
    """Baris resource_alias untuk tiap member papan sintetis, dicocokkan lewat username."""
    by_username = {r.aliases["trello_username"]: r.resource_id for r in world.resources}
    skip = uat_unmapped_member(board) if uat else None
    return [
        {
            "resource_id": by_username[m["username"]],
            "source": "trello",
            "alias": m["id"],
            "alias_key": m["id"].lower(),
            "username": m["username"],
            "display_name": m["fullName"],
        }
        for m in board["members"]
        if m["username"] != skip
    ]


def load_trello(connection: Connection, world: World, uat: bool = False) -> dict[str, int]:
    """Riwayat Trello sintetis ke staging, pemetaan list dan alias member, lalu bangun ulang
    event_log.

    Memakai transaksi `connection`: Session bergabung lewat savepoint, sehingga commit di
    `rebuild_event_log` tidak menutup transaksi pemuatan.
    """
    from app.integrations.trello.parser import parse_board_export
    from app.modules.data.event_log import rebuild_event_log
    from app.modules.data.resource_alias_models import ResourceAlias
    from app.modules.data.staging_models import TrelloListMapping
    from app.modules.data.trello_staging import save_trello_import

    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        board = trello_board(world)
        saved = save_trello_import(session, parse_board_export(board))
        mapped = 0
        for name, (status, phase) in TRELLO_LIST_MAPPING.items():
            if uat and name == UAT_UNMAPPED_LIST:
                continue
            result = session.execute(
                update(TrelloListMapping)
                .where(TrelloListMapping.list_name == name, TrelloListMapping.status.is_(None))
                .values(status=status, phase=phase)
            )
            mapped += result.rowcount
        if uat:
            # Staging yang sudah dimuat lebih dulu: buka lagi celah UAT, hanya bila nilainya
            # masih nilai sintetis (pemetaan yang sudah diubah orang dibiarkan).
            status, phase = TRELLO_LIST_MAPPING[UAT_UNMAPPED_LIST]
            session.execute(
                update(TrelloListMapping)
                .where(
                    TrelloListMapping.list_name == UAT_UNMAPPED_LIST,
                    TrelloListMapping.status == status,
                    TrelloListMapping.phase == phase,
                )
                .values(status=None, phase=None)
            )
            # Alias member celah dihapus hanya bila masih menunjuk resource sintetisnya; alias
            # yang sudah dipetakan ulang pengguna dibiarkan (review #95).
            gap = next(m for m in board["members"] if m["username"] == uat_unmapped_member(board))
            synthetic_resource = next(
                r.resource_id
                for r in world.resources
                if r.aliases["trello_username"] == gap["username"]
            )
            session.execute(
                delete(ResourceAlias).where(
                    ResourceAlias.source == "trello",
                    ResourceAlias.alias_key == gap["id"].lower(),
                    ResourceAlias.resource_id == synthetic_resource,
                )
            )
        aliased = len(
            session.execute(
                pg_insert(ResourceAlias)
                .values(trello_alias_rows(world, board, uat=uat))
                .on_conflict_do_nothing(index_elements=["source", "alias_key"])
                .returning(ResourceAlias.alias_id)
            ).all()
        )
        commits = load_teamgit(session, world) if uat else None
        report = rebuild_event_log(session)
    finally:
        session.close()
    inserted = {
        "staging_trello_action": saved.inserted,
        "trello_list_mapping": mapped,
        "resource_alias": aliased,
        "event_log": report.events,
    }
    if commits is not None:
        inserted["staging_commit"] = commits
    return inserted


def load_teamgit(session: Session, world: World) -> int:
    """Riwayat commit sintetis per proyek ke staging_commit, satu job teamgit per repositori.

    Sama dengan mengunggah `raw/git/<project_id>.log` lewat POST /data/imports/teamgit.
    Repositori yang sudah punya commit dilewati, supaya perintah aman diulang.
    """
    from app.integrations.teamgit.parser import parse_git_log
    from app.modules.data.commit_models import StagingCommit
    from app.modules.data.import_job_models import ImportJob
    from app.modules.data.teamgit_staging import save_commits

    written = 0
    for project_id, entries in sorted(git_commits(world).items()):
        present = session.scalar(
            select(func.count())
            .select_from(StagingCommit)
            .where(StagingCommit.repository == project_id)
        )
        if present:
            continue
        result = parse_git_log(format_git_log(entries))
        job = ImportJob(
            source="teamgit",
            trigger="manual",
            status="running",
            triggered_by="synthetic.load",
        )
        session.add(job)
        session.flush()
        count = save_commits(session, result, job.job_id, project_id, project_id)
        job.status, job.finished_at = "succeeded", func.now()
        job.rows_read, job.rows_written = result.total_blocks, count
        job.details = {
            "file_name": f"{project_id}.log",
            "repository": project_id,
            "project_id": project_id,
        }
        session.flush()
        written += count
    return written


def uat_member(connection: Connection, as_of: date) -> tuple[str, int, int] | None:
    """Anggota untuk akun uat_anggota (UAT-10): (resource_id, task aktif, task lewat rencana).

    Memakai penugasan terakhir per task, sama dengan tab Task saya. Diutamakan anggota yang punya
    task Dikerjakan atau Dalam QA (tombol Tandai terhambat) dan task yang lewat rencana (tombol
    Catat overrun).
    """
    row = connection.execute(
        text(
            """
            WITH current AS (
                SELECT DISTINCT ON (a.task_id) a.task_id, a.resource_id
                FROM assignments a
                ORDER BY a.task_id, a.assigned_date DESC
            ), counted AS (
                SELECT c.resource_id,
                       count(*) FILTER (WHERE t.status IN ('in_progress', 'in_qa')) AS active,
                       count(*) FILTER (
                           WHERE t.status NOT IN ('done', 'dropped') AND t.planned_finish < :as_of
                       ) AS late
                FROM current c JOIN tasks t ON t.task_id = c.task_id
                GROUP BY c.resource_id
            )
            SELECT resource_id, active, late FROM counted
            WHERE active > 0
            ORDER BY (late > 0) DESC, active DESC, resource_id
            LIMIT 1
            """
        ),
        {"as_of": as_of},
    ).first()
    return (row.resource_id, row.active, row.late) if row else None


def print_uat_member(connection: Connection, as_of: date) -> None:
    member = uat_member(connection, as_of)
    if member is None:
        print("uat_anggota: tidak ada anggota dengan task Dikerjakan atau Dalam QA")
        return
    resource_id, active, late = member
    print(
        f"uat_anggota: pakai --resource-id {resource_id} "
        f"({active} task Dikerjakan/Dalam QA, {late} task lewat rencana per {as_of.isoformat()})"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m synthetic.load", description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 11, 6))
    parser.add_argument(
        "--with-trello",
        action="store_true",
        help="ikut isi riwayat Trello, pemetaan list, dan event log (untuk Process Map)",
    )
    parser.add_argument(
        "--uat",
        action="store_true",
        help="siapkan data untuk skenario UAT (sekaligus --with-trello); lihat docs/UAT.md",
    )
    parser.add_argument(
        "--trello-only",
        action="store_true",
        help="hanya isi riwayat Trello dan event log untuk final sources yang sudah dimuat",
    )
    args = parser.parse_args(argv)

    # Dibaca lewat pengaturan aplikasi (environment, .env, dan SECRETS_DIR), sama seperti API,
    # supaya pengaman ini tetap berlaku walau perintah dijalankan langsung di server.
    from app.core.config import get_settings

    if get_settings().app_env == "production":
        print("ditolak: APP_ENV=production tidak boleh diisi data sintetis", file=sys.stderr)
        return 2

    from app.db.session import engine

    if args.trello_only:
        with engine.begin() as connection:
            if not connection.scalar(text("SELECT count(*) FROM tasks")):
                print("ditolak: tasks masih kosong; muat final sources dulu", file=sys.stderr)
                return 1
            inserted = load_trello(connection, build_world(args.seed, args.as_of), uat=args.uat)
            print(f"riwayat Trello sintetis seed {args.seed} per {args.as_of.isoformat()} dimuat")
            for name, count in inserted.items():
                print(f"  {name}: {count}")
            if args.uat:
                print_uat_member(connection, args.as_of)
        return 0

    try:
        with engine.begin() as connection:
            inserted = load(
                connection, args.seed, args.as_of, with_trello=args.with_trello, uat=args.uat
            )
            total = sum(inserted.values())
            print(
                f"data sintetis seed {args.seed} per {args.as_of.isoformat()} dimuat: {total} baris"
            )
            for name, count in inserted.items():
                print(f"  {name}: {count}")
            if args.uat:
                print_uat_member(connection, args.as_of)
    except NotEmptyError as exc:
        print(f"ditolak: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
