"""DIG-242: konfirmasi konflik perubahan manual vs impor Project Plan."""

from sqlalchemy import select

from app.modules.data.audit_models import AuditLog
from app.modules.data.manual_change import kept_values
from app.modules.data.manual_change_models import TaskManualChange
from app.modules.data.models import Task
from tests.conftest import REQUIRES_DB, error_fields
from tests.test_etl_load import DONE, load_one, setup  # noqa: F401 (fixture)

pytestmark = REQUIRES_DB

URL = "/api/v1/data/task-conflicts"
REOPENED = {"actual_start": "02/11/2026"}  # impor membuka lagi task: Dikerjakan, tanpa selesai


def dod_conflict(client, db, setup):  # noqa: F811
    """Task selesai dari impor, DoD dicentang di aplikasi, lalu impor membuka task lagi."""
    load_one(db, setup, DONE)
    response = client.patch("/api/v1/data/tasks/TSK-0001/status", json={"dod_fulfilled": True})
    assert response.status_code == 200, response.text
    task, report = load_one(db, setup, REOPENED)
    assert (task.status, task.dod_fulfilled) == ("done", True)
    return report


def resolve(client, resolution, field="status", task_id="TSK-0001"):
    return client.post(f"{URL}/{task_id}", json={"field": field, "resolution": resolution})


def rows(db, field=None):
    query = select(TaskManualChange).order_by(TaskManualChange.change_id)
    if field:
        query = query.where(TaskManualChange.field == field)
    db.expire_all()
    return list(db.scalars(query))


def test_lists_open_conflict_with_held_columns(client, db, setup):  # noqa: F811
    report = dod_conflict(client, db, setup)
    response = client.get(URL, params={"project_id": setup["project"]})
    assert response.status_code == 200, response.text
    [item] = response.json()
    assert (item["task_id"], item["project_id"]) == ("TSK-0001", setup["project"])
    assert item["import_job_id"] == report.job_id
    fields = {f["field"]: f for f in item["fields"]}
    assert set(fields) == {"status", "actual_finish", "dod_fulfilled"}
    assert (fields["dod_fulfilled"]["current"], fields["dod_fulfilled"]["incoming"]) == (
        "true",
        "false",
    )
    assert fields["dod_fulfilled"]["held_with"] is None
    assert fields["status"]["held_with"] == "dod_fulfilled"
    assert (fields["status"]["current"], fields["status"]["incoming"]) == ("done", "in_progress")
    assert fields["actual_finish"]["incoming"] is None
    assert fields["dod_fulfilled"]["source"] == "status_update"
    assert fields["dod_fulfilled"]["changed_by"] == "penguji"
    # Tanpa filter proyek hasilnya sama.
    assert client.get(URL).json() == response.json()


def test_no_conflict_without_manual_change(client, db, setup):  # noqa: F811
    load_one(db, setup, DONE)
    load_one(db, setup, REOPENED)
    assert client.get(URL).json() == []


def test_import_taken_applies_the_whole_status_group(client, db, setup):  # noqa: F811
    report = dod_conflict(client, db, setup)
    response = resolve(client, "import_taken", field="actual_finish")
    assert response.status_code == 200, response.text
    assert response.json() == []
    db.expire_all()
    task = db.get(Task, "TSK-0001")
    assert (task.status, task.actual_finish, task.dod_fulfilled) == ("in_progress", None, False)
    assert [r.resolution for r in rows(db)] == ["import_taken"]
    audit = db.scalars(
        select(AuditLog).where(AuditLog.source == "form", AuditLog.entity_id == "TSK-0001")
    ).all()[-1]
    assert audit.import_job_id == report.job_id
    assert audit.after["status"] == "in_progress" and "import_taken" in audit.note
    # Impor yang sama setelahnya tidak menemukan konflik lagi.
    _, again = load_one(db, setup, REOPENED)
    assert again.conflicts == []
    assert client.get(URL).json() == []


def test_kept_survives_the_same_import(client, db, setup):  # noqa: F811
    dod_conflict(client, db, setup)
    response = resolve(client, "kept")
    assert response.status_code == 200, response.text
    assert response.json() == []
    task = db.get(Task, "TSK-0001")
    assert (task.status, task.dod_fulfilled) == ("done", True)
    marks = {r.field: (r.resolution, r.kept_incoming) for r in rows(db)}
    assert marks == {
        "dod_fulfilled": ("kept", "false"),
        "status": ("kept", "in_progress"),
        "actual_finish": ("kept", None),
    }
    audit = db.scalars(select(AuditLog).where(AuditLog.source == "form")).all()[-1]
    assert audit.before["status"] == "in_progress" and audit.after["status"] == "done"
    assert "kept" in audit.note

    # Project Plan belum dikoreksi: nilai aplikasi tetap dan tidak dilaporkan ulang.
    task, again = load_one(db, setup, REOPENED)
    assert (task.status, task.dod_fulfilled) == ("done", True)
    assert task.actual_finish is not None
    assert again.conflicts == []
    assert client.get(URL).json() == []

    # Project Plan berubah: seluruh kelompok status diambil dari impor.
    task, later = load_one(db, setup, {"actual_start": "03/11/2026"})
    assert (task.status, str(task.actual_start), task.actual_finish, task.dod_fulfilled) == (
        "in_progress",
        "2026-11-03",
        None,
        False,
    )
    assert later.conflicts == []


def test_closed_or_unknown_conflict_is_409(client, db, setup):  # noqa: F811
    dod_conflict(client, db, setup)
    assert resolve(client, "kept").status_code == 200
    response = resolve(client, "import_taken")
    assert response.status_code == 409, response.text
    assert error_fields(response) == ["status"]
    assert resolve(client, "kept", field="priority_rank").status_code == 409


def test_unknown_task_and_bad_body(client, db, setup):  # noqa: F811
    assert resolve(client, "kept", task_id="TSK-9999").status_code == 404
    assert resolve(client, "batal").status_code == 422
    response = client.post(
        f"{URL}/TSK-0001", json={"field": "status", "resolution": "kept", "x": 1}
    )
    assert response.status_code == 422


def test_manual_change_after_kept_cancels_the_mark(client, db, setup):  # noqa: F811
    """Perubahan dari aplikasi setelah kept membuat penanda lama tidak berlaku."""
    dod_conflict(client, db, setup)
    assert resolve(client, "kept").status_code == 200
    assert set(kept_values(db, ["TSK-0001"])["TSK-0001"]) == {
        "status",
        "actual_finish",
        "dod_fulfilled",
    }
    response = client.patch(
        "/api/v1/data/tasks/TSK-0001/status",
        json={"status": "in_progress", "actual_finish": None, "dod_fulfilled": False},
    )
    assert response.status_code == 200, response.text
    task, report = load_one(db, setup, REOPENED)
    assert (task.status, report.conflicts) == ("in_progress", [])
    assert kept_values(db, ["TSK-0001"]) == {}


def test_new_conflict_after_kept_still_covers_the_whole_status_group(client, db, setup):  # noqa: F811
    """Kolom yang pernah dipertahankan ikut dilaporkan bila kolom status lain konflik lagi.

    Temuan review Davi di #90: tanpa ini laporan hanya berisi actual_finish, dan import_taken
    menghasilkan task selesai tanpa tanggal selesai.
    """
    dod_conflict(client, db, setup)
    assert resolve(client, "kept").status_code == 200
    response = client.patch(
        "/api/v1/data/tasks/TSK-0001/status", json={"actual_finish": "2026-11-05"}
    )
    assert response.status_code == 200, response.text
    load_one(db, setup, REOPENED)
    [item] = client.get(URL).json()
    assert {f["field"] for f in item["fields"]} == {"status", "actual_finish", "dod_fulfilled"}

    response = resolve(client, "import_taken")
    assert response.status_code == 200, response.text
    db.expire_all()
    task = db.get(Task, "TSK-0001")
    assert (task.status, task.actual_finish, task.dod_fulfilled) == ("in_progress", None, False)
