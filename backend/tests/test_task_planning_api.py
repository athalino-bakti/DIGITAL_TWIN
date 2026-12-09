"""DIG-237 dan DIG-239: kompleksitas, story point, dan perbandingan mandays (PostgreSQL)."""

from datetime import date

import pytest
from sqlalchemy import select

from app.modules.data.audit_models import AuditLog
from app.modules.data.manual_change import merge_task_import, open_changes
from app.modules.data.models import ComplexityLevel, Holiday, Task
from tests.conftest import REQUIRES_DB, error_fields

pytestmark = REQUIRES_DB

DATA = "/api/v1/data"


@pytest.fixture
def project_id(client, db) -> str:
    response = client.post(
        f"{DATA}/projects",
        json={
            "project_name": "SIKEP",
            "process_owner": "Urusan Kepegawaian",
            "priority_rank": 1,
            "start_date": "2026-01-05",
            "target_launch_date": "2026-06-30",
            "status": "development",
        },
    )
    return response.json()["project_id"]


def add_task(db, project_id, task_id="TSK-0001", days=5.0, **values) -> None:
    defaults = {
        "feature_name": "Cuti",
        "task_name": f"Task {task_id}",
        "required_role_id": "ROLE-BE",
        "complexity_id": "CX-M",
        "priority_rank": 1,
        "phase": "be_dev",
        "planned_start": date(2026, 3, 2),
        "planned_finish": date(2026, 3, 6),
        "status": "not_started",
    }
    db.add(Task(task_id=task_id, project_id=project_id, estimated_days=days, **(defaults | values)))
    db.commit()


def patch(client, body, task_id="TSK-0001"):
    return client.patch(f"{DATA}/tasks/{task_id}/planning", json=body)


def test_set_change_and_clear_story_points(client, db, project_id):
    add_task(db, project_id)
    assert client.get(f"{DATA}/tasks/TSK-0001").json()["story_points"] is None
    for value in (5, 8, None):
        response = patch(client, {"story_points": value})
        assert response.status_code == 200, response.text
        assert response.json()["story_points"] == value
        assert client.get(f"{DATA}/tasks").json()[0]["story_points"] == value


def test_only_sent_fields_change(client, db, project_id):
    add_task(db, project_id)
    patch(client, {"story_points": 3})
    body = patch(client, {"complexity_id": "CX-H"}).json()
    assert (body["complexity_id"], body["story_points"]) == ("CX-H", 3)


def test_complexity_change_is_audited_and_survives_import(client, db, project_id):
    add_task(db, project_id)
    patch(client, {"complexity_id": "CX-H"})
    audit = db.scalars(select(AuditLog).where(AuditLog.entity_id == "TSK-0001")).all()
    assert (audit[-1].before, audit[-1].after) == (
        {"complexity_id": "CX-M"},
        {"complexity_id": "CX-H"},
    )
    pending = open_changes(db, ["TSK-0001"])["TSK-0001"]
    merged = merge_task_import({"complexity_id": "CX-H"}, {"complexity_id": "CX-M"}, pending)
    assert merged.updates == {}
    assert [c.field for c in merged.conflicts] == ["complexity_id"]


@pytest.mark.parametrize(
    "body", [{"story_points": 4}, {"complexity_id": None}, {"complexity_id": "CX-ZZ"}, {"x": 1}]
)
def test_invalid_values_are_rejected(client, db, project_id, body):
    add_task(db, project_id)
    response = patch(client, body)
    assert response.status_code == 422
    assert next(iter(body)) in error_fields(response)


def test_unknown_task_is_404(client):
    assert patch(client, {"story_points": 3}, "TSK-9999").status_code == 404


def test_mandays_compare_estimate_and_actual_with_master_range(client, db, project_id):
    level = db.get(ComplexityLevel, "CX-M")
    low, high = level.min_days, level.max_days
    db.add(Holiday(holiday_date=date(2026, 3, 4), holiday_name="Libur sintetis"))
    # Senin 2 s.d. Senin 9 Maret = 6 hari kerja, dikurangi 1 libur = 5.
    add_task(
        db,
        project_id,
        "TSK-0001",
        high,
        status="done",
        actual_start=date(2026, 3, 2),
        actual_finish=date(2026, 3, 9),
    )
    add_task(db, project_id, "TSK-0002", high + 2)
    add_task(db, project_id, "TSK-0003", low / 2)
    add_task(db, project_id, "TSK-0004", 99.0, status="dropped")

    body = client.get(f"{DATA}/complexity-levels/mandays").json()
    medium = next(row for row in body if row["complexity_id"] == "CX-M")
    assert (medium["task_count"], medium["below_range"], medium["above_range"]) == (3, 1, 1)
    assert medium["estimated_total"] == round(high + high + 2 + low / 2, 2)
    assert (medium["done_count"], medium["actual_avg"]) == (1, 5.0)
    empty = next(row for row in body if row["complexity_id"] == "CX-L")
    assert (empty["task_count"], empty["estimated_avg"], empty["actual_avg"]) == (0, None, None)

    other = client.get(f"{DATA}/complexity-levels/mandays", params={"project_id": "PRJ-999"}).json()
    assert sum(row["task_count"] for row in other) == 0
