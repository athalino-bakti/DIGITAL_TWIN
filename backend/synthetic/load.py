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
"""

import argparse
import sys
from datetime import date

from sqlalchemy import func, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from synthetic.final_sources import final_source_rows
from synthetic.raw_sources import TRELLO_LISTS, trello_board
from synthetic.world import World, build_world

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
    connection: Connection, seed: int, as_of: date, with_trello: bool = False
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
    if with_trello:
        inserted.update(load_trello(connection, world))
    return inserted


def trello_alias_rows(world: World, board: dict) -> list[dict[str, str]]:
    """Baris resource_alias untuk tiap member papan sintetis, dicocokkan lewat username."""
    by_username = {r.aliases["trello_username"]: r.resource_id for r in world.resources}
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
    ]


def load_trello(connection: Connection, world: World) -> dict[str, int]:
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
            result = session.execute(
                update(TrelloListMapping)
                .where(TrelloListMapping.list_name == name, TrelloListMapping.status.is_(None))
                .values(status=status, phase=phase)
            )
            mapped += result.rowcount
        aliased = len(
            session.execute(
                pg_insert(ResourceAlias)
                .values(trello_alias_rows(world, board))
                .on_conflict_do_nothing(index_elements=["source", "alias_key"])
                .returning(ResourceAlias.alias_id)
            ).all()
        )
        report = rebuild_event_log(session)
    finally:
        session.close()
    return {
        "staging_trello_action": saved.inserted,
        "trello_list_mapping": mapped,
        "resource_alias": aliased,
        "event_log": report.events,
    }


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
            inserted = load_trello(connection, build_world(args.seed, args.as_of))
        print(f"riwayat Trello sintetis seed {args.seed} per {args.as_of.isoformat()} dimuat")
        for name, count in inserted.items():
            print(f"  {name}: {count}")
        return 0

    try:
        with engine.begin() as connection:
            inserted = load(connection, args.seed, args.as_of, with_trello=args.with_trello)
    except NotEmptyError as exc:
        print(f"ditolak: {exc}", file=sys.stderr)
        return 1
    total = sum(inserted.values())
    print(f"data sintetis seed {args.seed} per {args.as_of.isoformat()} dimuat: {total} baris")
    for name, count in inserted.items():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
