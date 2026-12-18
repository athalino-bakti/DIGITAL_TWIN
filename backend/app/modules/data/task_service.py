"""Daftar task dan pembaruan status task secara manual (DIG-36, DIG-161).

Status proyek dan `actual_launch_date` sudah bisa diubah lewat PATCH /data/projects (DIG-20).

Aturan status di bawah dicek terhadap 1.200 task di dataset dosbim (`puti_datasets.xlsx`)
dan tidak ada satu baris pun yang dilanggar:

| status | actual_start | actual_finish |
| --- | --- | --- |
| not_started | kosong | kosong |
| in_progress, blocked, in_qa | wajib | kosong |
| on_hold, dropped | boleh | kosong |
| done | wajib | wajib |

`dod_fulfilled = true` hanya untuk task berstatus done (di dataset dosbim 500 dari 527 task
done memenuhi DoD, dan tidak ada task lain yang memenuhinya). `actual_start` boleh lebih awal
dari `planned_start` (296 task di dataset dosbim).
"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import AppUser
from app.modules.data.audit import record_audit
from app.modules.data.enums import TaskStatus
from app.modules.data.manual_change import record_task_changes, snapshot
from app.modules.data.models import Assignment, ComplexityLevel, Project, Task
from app.modules.data.service import (
    DataValidationError,
    FieldError,
    NotFoundError,
    commit,
)
from app.modules.data.story_point_models import TaskStoryPoint
from app.modules.data.task_schemas import TaskPlanningUpdate, TaskRead, TaskStatusUpdate


class TaskNotFoundError(NotFoundError):
    label = "Task"


STATUS_LABEL = {
    TaskStatus.NOT_STARTED: "belum dimulai",
    TaskStatus.IN_PROGRESS: "sedang dikerjakan",
    TaskStatus.BLOCKED: "terhambat",
    TaskStatus.ON_HOLD: "ditunda",
    TaskStatus.IN_QA: "dalam QA",
    TaskStatus.DONE: "selesai",
    TaskStatus.DROPPED: "dibatalkan",
}
NEEDS_START = frozenset({TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.IN_QA})
NOT_NULL = frozenset({"status", "dod_fulfilled"})


def check_task_status_rules(values: Mapping[str, Any]) -> list[FieldError]:
    """Aturan status, tanggal aktual, dan DoD untuk satu task tanpa menyentuh basis data."""
    status = TaskStatus(values["status"])
    start = values.get("actual_start")
    finish = values.get("actual_finish")
    label = STATUS_LABEL[status]
    errors: list[FieldError] = []

    if status == TaskStatus.NOT_STARTED and start is not None:
        errors.append(
            FieldError("actual_start", f"Harus kosong untuk task {label}", "start_not_allowed")
        )
    if (status in NEEDS_START or status == TaskStatus.DONE) and start is None:
        errors.append(
            FieldError("actual_start", f"Wajib diisi untuk task {label}", "start_required")
        )
    if status == TaskStatus.DONE:
        if finish is None:
            errors.append(
                FieldError("actual_finish", "Wajib diisi untuk task selesai", "finish_required")
            )
    elif finish is not None:
        errors.append(
            FieldError(
                "actual_finish",
                f"Harus kosong selama task belum selesai ({label})",
                "finish_not_allowed",
            )
        )
    if start is not None and finish is not None and finish < start:
        errors.append(
            FieldError(
                "actual_finish", "Tidak boleh lebih awal dari tanggal mulai aktual", "date_order"
            )
        )
    if values.get("dod_fulfilled") and status != TaskStatus.DONE:
        errors.append(
            FieldError(
                "dod_fulfilled",
                "Definition of Done hanya bisa terpenuhi untuk task selesai",
                "dod_not_done",
            )
        )
    return errors


def to_read(task: Task, project_name: str, story_points: int | None) -> TaskRead:
    return TaskRead(
        task_id=task.task_id,
        project_id=task.project_id,
        project_name=project_name,
        feature_name=task.feature_name,
        task_name=task.task_name,
        required_role_id=task.required_role_id,
        complexity_id=task.complexity_id,
        priority_rank=task.priority_rank,
        estimated_days=task.estimated_days,
        phase=task.phase,
        planned_start=task.planned_start,
        planned_finish=task.planned_finish,
        actual_start=task.actual_start,
        actual_finish=task.actual_finish,
        status=task.status,
        qa_reject_count=task.qa_reject_count,
        dod_fulfilled=task.dod_fulfilled,
        story_points=story_points,
    )


def _query():
    return (
        select(Task, Project.project_name, TaskStoryPoint.story_points)
        .join(Project, Project.project_id == Task.project_id)
        .outerjoin(TaskStoryPoint, TaskStoryPoint.task_id == Task.task_id)
    )


def _only_assigned_to(query, resource_id: str | None):
    """Batasi ke task yang pernah atau sedang ditugaskan ke anggota ini (DIG-94).

    Akun yang belum ditautkan ke data anggota (`resource_id` kosong) tidak melihat task apa pun.
    """
    owned = select(Assignment.task_id).where(Assignment.resource_id == resource_id)
    return query.where(Task.task_id.in_(owned))


def list_tasks(
    db: Session,
    project_id: str | None = None,
    status: list[TaskStatus] | None = None,
    required_role_id: str | None = None,
    *,
    own: bool = False,
    resource_id: str | None = None,
) -> list[TaskRead]:
    """Urut per proyek, lalu prioritas (1 lebih dulu), lalu jadwal rencana.

    `own=True` membatasi hasil ke task milik `resource_id` (Anggota Tim, DIG-94)."""
    query = _query().order_by(Task.project_id, Task.priority_rank, Task.planned_start, Task.task_id)
    if own:
        query = _only_assigned_to(query, resource_id)
    if project_id is not None:
        query = query.where(Task.project_id == project_id)
    if status:
        query = query.where(Task.status.in_(status))
    if required_role_id is not None:
        query = query.where(Task.required_role_id == required_role_id)
    return [to_read(*row) for row in db.execute(query)]


def get_task(
    db: Session, task_id: str, *, own: bool = False, resource_id: str | None = None
) -> TaskRead:
    """Task milik anggota lain dilaporkan tidak ditemukan bila `own=True` (DIG-94)."""
    query = _query().where(Task.task_id == task_id)
    if own:
        query = _only_assigned_to(query, resource_id)
    row = db.execute(query).first()
    if row is None:
        raise TaskNotFoundError(task_id)
    return to_read(*row)


def update_task_status(
    db: Session, task_id: str, payload: TaskStatusUpdate, changed_by: int | None = None
) -> TaskRead:
    """Ubah status, tanggal aktual, atau DoD. Kolom yang berubah dicatat di `task_manual_change`
    (source `status_update`) supaya impor berikutnya tidak menimpanya tanpa konfirmasi.

    Baris task dikunci (DIG-241), sama seperti jalur change request dan blocker, supaya dua
    pembaruan bersamaan tidak mencatat `old_value` yang basi."""
    task = db.get(Task, task_id, with_for_update=True)
    if task is None:
        raise TaskNotFoundError(task_id)
    changes = payload.model_dump(exclude_unset=True)
    errors = [
        FieldError(field, "Kolom ini wajib diisi", "missing")
        for field, value in changes.items()
        if value is None and field in NOT_NULL
    ]
    if errors:
        raise DataValidationError(errors)
    current = {
        "status": task.status,
        "actual_start": task.actual_start,
        "actual_finish": task.actual_finish,
        "dod_fulfilled": task.dod_fulfilled,
    }
    errors = check_task_status_rules(current | changes)
    if errors:
        raise DataValidationError(errors)
    before = snapshot(task)
    for field, value in changes.items():
        setattr(task, field, value)
    record_task_changes(db, task, before, "status_update", changed_by=changed_by)
    commit(db)
    return get_task(db, task_id)


def update_task_planning(
    db: Session, task_id: str, payload: TaskPlanningUpdate, user: AppUser
) -> TaskRead:
    """Isi kompleksitas D-05 dan story point satu task (DIG-239).

    Estimasi di luar rentang hari level tidak ditolak, karena estimasi berasal dari kesepakatan
    tim di Project Plan; backlog hanya menandainya. Perubahan kompleksitas dicatat sebagai
    perubahan manual supaya tidak tertimpa impor, dan keduanya masuk `audit_log`. Baris task
    dikunci seperti di `update_task_status` (DIG-241).
    """
    task = db.get(Task, task_id, with_for_update=True)
    if task is None:
        raise TaskNotFoundError(task_id)
    changes = payload.model_dump(exclude_unset=True)
    point = db.get(TaskStoryPoint, task_id)
    old = {
        "complexity_id": task.complexity_id,
        "story_points": point.story_points if point else None,
    }
    if "complexity_id" in changes:
        level = changes["complexity_id"]
        if level is None:
            raise DataValidationError(
                [FieldError("complexity_id", "Kolom ini wajib diisi", "missing")]
            )
        if db.get(ComplexityLevel, level) is None:
            raise DataValidationError(
                [FieldError("complexity_id", f"Level {level} tidak terdaftar", "level_not_found")]
            )
        before = snapshot(task)
        task.complexity_id = level
        record_task_changes(db, task, before, "planning", changed_by=user.user_id)
    if "story_points" in changes:
        value = changes["story_points"]
        if value is None:
            if point is not None:
                db.delete(point)
        elif point is None:
            db.add(TaskStoryPoint(task_id=task_id, story_points=value))
        else:
            point.story_points = value
    record_audit(
        db,
        action="update",
        entity="tasks",
        entity_id=task_id,
        source="form",
        actor=user,
        before=old,
        after=old | changes,
    )
    commit(db)
    return get_task(db, task_id)
