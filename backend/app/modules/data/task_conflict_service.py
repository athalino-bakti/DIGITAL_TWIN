"""Konfirmasi konflik perubahan manual vs impor Project Plan (DIG-242, story DIG-36).

Konflik ditulis ETL ke laporan job Project Plan terakhir tiap proyek
(`import_job.details["etl"]["conflicts"]`, lihat `etl.load.upsert_tasks`). Satu konflik masih
terbuka selama perubahan manual yang memicunya belum ditutup dan nilai task belum sama dengan
nilai impor. Kolom kelompok status (`STATUS_GROUP`) dikonfirmasi bersama, termasuk kolom yang
hanya ikut ditahan (`held_with`), supaya nilai aplikasi dan nilai impor tidak tercampur.

- `kept`: nilai aplikasi dipertahankan. Perubahan manual ditutup `kept` dan nilai impor yang
  ditolak disimpan di `kept_incoming`, sehingga impor berikutnya dengan nilai yang sama tidak
  menimpanya. Kolom yang hanya ikut ditahan mendapat baris `kept` sendiri dengan nilai yang tidak
  berubah, karena penandanya dibaca per kolom.
- `import_taken`: nilai impor diterapkan setelah dicek dengan aturan status dan tanggal aktual
  (`check_task_status_rules`), lalu perubahan manualnya ditutup `import_taken`.

Keduanya dicatat di `audit_log` (source `form`) dengan nomor job impor asal konflik.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import AppUser
from app.modules.data.audit import record_audit
from app.modules.data.import_job_models import ImportJob
from app.modules.data.manual_change import STATUS_GROUP, OpenChange, open_changes, settle, to_text
from app.modules.data.manual_change_models import TRACKED_FIELDS, TaskManualChange
from app.modules.data.models import Task
from app.modules.data.service import ConflictError, DataValidationError, commit

RESOLUTIONS = ("kept", "import_taken")


@dataclass(frozen=True)
class FieldConflict:
    field: str
    current: str | None
    incoming: str | None
    held_with: str | None
    source: str
    changed_at: datetime
    changed_by: str | None  # nama lengkap pengubah, kosong bila akunnya sudah dihapus


@dataclass(frozen=True)
class TaskConflict:
    task_id: str
    task_name: str
    project_id: str
    import_job_id: int
    fields: list[FieldConflict]


def _latest_jobs(db: Session, project_ids: Iterable[str] | None) -> dict[str, int]:
    """Job Project Plan sukses terakhir per proyek, sama dengan yang dipakai ETL."""
    from app.modules.data.etl.load import latest_plan_job, plan_projects

    projects = list(project_ids) if project_ids is not None else plan_projects(db)
    jobs = {p: latest_plan_job(db, p) for p in projects}
    return {p: job for p, job in jobs.items() if job is not None}


def _reported(db: Session, job_id: int) -> list[dict[str, Any]]:
    job = db.get(ImportJob, job_id)
    conflicts = ((job.details or {}).get("etl") or {}).get("conflicts") or [] if job else []
    return [c for c in conflicts if c.get("field") in TRACKED_FIELDS and c.get("task_id")]


def list_conflicts(
    db: Session, project_id: str | None = None, task_id: str | None = None
) -> list[TaskConflict]:
    """Konflik yang masih terbuka, per task. Bisa dipersempit ke satu proyek atau satu task."""
    if task_id is not None:
        task = db.get(Task, task_id)
        if task is None:
            return []
        project_id = task.project_id
    jobs = _latest_jobs(db, [project_id] if project_id else None)
    reported = [
        (job_id, entry)
        for job_id in jobs.values()
        for entry in _reported(db, job_id)
        if task_id is None or entry["task_id"] == task_id
    ]
    task_ids = {entry["task_id"] for _, entry in reported}
    pending = open_changes(db, task_ids)
    tasks = {t.task_id: t for t in db.scalars(select(Task).where(Task.task_id.in_(task_ids)))}
    user_ids = {c.changed_by for fields in pending.values() for c in fields.values()}
    names = dict(
        db.execute(
            select(AppUser.user_id, AppUser.full_name).where(AppUser.user_id.in_(user_ids))
        ).all()
    )

    grouped: dict[str, TaskConflict] = {}
    for job_id, entry in reported:
        task = tasks.get(entry["task_id"])
        changes = pending.get(entry["task_id"], {})
        trigger = changes.get(entry["held_with"] or entry["field"])
        if task is None or trigger is None:
            continue  # sudah ditutup (kept, import_taken, caught_up) atau task dihapus
        current = to_text(getattr(task, entry["field"]))
        if current == entry["incoming"]:
            continue  # nilai task sudah sama dengan impor
        item = grouped.setdefault(
            task.task_id, TaskConflict(task.task_id, task.task_name, task.project_id, job_id, [])
        )
        item.fields.append(
            FieldConflict(
                field=entry["field"],
                current=current,
                incoming=entry["incoming"],
                held_with=entry["held_with"],
                source=trigger.source,
                changed_at=trigger.changed_at,
                changed_by=names.get(trigger.changed_by),
            )
        )
    order = {name: i for i, name in enumerate(TRACKED_FIELDS)}
    for item in grouped.values():
        item.fields.sort(key=lambda f: order[f.field])
    return sorted(grouped.values(), key=lambda c: (c.project_id, c.task_id))


def _unit(conflict: TaskConflict, field: str) -> list[FieldConflict]:
    """Kolom yang dikonfirmasi bersama: seluruh kelompok status, atau satu kolom saja."""
    if field in STATUS_GROUP:
        return [f for f in conflict.fields if f.field in STATUS_GROUP]
    return [f for f in conflict.fields if f.field == field]


def _incoming_values(fields: list[FieldConflict]) -> dict[str, Any]:
    from app.modules.data.etl.load import typed

    return typed({f.field: f.incoming or "" for f in fields}, [f.field for f in fields])


def _keep(
    db: Session, task: Task, unit: list[FieldConflict], pending: dict[str, OpenChange], user
) -> None:
    for item in unit:
        change = pending.get(item.field)
        if change is not None:
            settle(db, change.change_ids, "kept")
            db.execute(
                update(TaskManualChange)
                .where(TaskManualChange.change_id == max(change.change_ids))
                .values(kept_incoming=item.incoming)
            )
        else:
            # Kolom yang hanya ikut ditahan: penanda kept per kolom, nilainya tidak berubah.
            db.add(
                TaskManualChange(
                    task_id=task.task_id,
                    field=item.field,
                    old_value=item.current,
                    new_value=item.current,
                    source=item.source,
                    changed_by=user.user_id,
                    resolution="kept",
                    resolved_at=func.now(),
                    kept_incoming=item.incoming,
                )
            )


def _take_import(
    db: Session, task: Task, unit: list[FieldConflict], pending: dict[str, OpenChange]
) -> dict[str, Any]:
    from app.modules.data.task_service import check_task_status_rules

    values = _incoming_values(unit)
    if any(f.field in STATUS_GROUP for f in unit):
        merged = {name: getattr(task, name) for name in STATUS_GROUP} | values
        errors = check_task_status_rules(merged)
        if errors:
            raise DataValidationError(errors)
    for name, value in values.items():
        setattr(task, name, value)
    for item in unit:
        change = pending.get(item.field)
        if change is not None:
            settle(db, change.change_ids, "import_taken")
    return values


def resolve_conflict(
    db: Session, task_id: str, field: str, resolution: str, user: AppUser
) -> list[TaskConflict]:
    """Tutup satu konflik sebagai `kept` atau `import_taken`. Mengembalikan sisa konflik task.

    Baris task dikunci seperti jalur ubah status (DIG-241), supaya dua konfirmasi bersamaan
    tidak menutup konflik yang sama dua kali.
    """
    from app.modules.data.task_service import TaskNotFoundError

    if resolution not in RESOLUTIONS:
        raise ValueError(resolution)
    task = db.get(Task, task_id, with_for_update=True)
    if task is None:
        raise TaskNotFoundError(task_id)
    conflict = next(iter(list_conflicts(db, task_id=task_id)), None)
    unit = _unit(conflict, field) if conflict else []
    if not unit:
        raise ConflictError("Konflik ini tidak ditemukan atau sudah ditutup", field)
    pending = open_changes(db, [task_id]).get(task_id, {})
    before = {f.field: f.current for f in unit}
    incoming = {f.field: f.incoming for f in unit}
    if resolution == "kept":
        _keep(db, task, unit, pending, user)
        audit_before, audit_after = incoming, before
        note = "Konflik impor ditutup kept: nilai aplikasi dipertahankan, nilai impor ditolak"
    else:
        _take_import(db, task, unit, pending)
        audit_before, audit_after = before, incoming
        note = "Konflik impor ditutup import_taken: nilai impor diterapkan"
    record_audit(
        db,
        action="update",
        entity="tasks",
        entity_id=task_id,
        source="form",
        actor=user,
        import_job_id=conflict.import_job_id,
        before=audit_before,
        after=audit_after,
        note=note,
    )
    commit(db)
    return list_conflicts(db, task_id=task_id)
