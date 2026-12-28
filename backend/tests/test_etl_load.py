"""DIG-134: ETL staging ke tasks, task_dependencies, assignments terhadap PostgreSQL sungguhan."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select, text

from app.modules.data.audit_models import AuditLog
from app.modules.data.etl.load import run, run_project
from app.modules.data.import_job_models import ImportJob
from app.modules.data.manual_change_models import TaskManualChange
from app.modules.data.models import Assignment, Task, TaskDependency
from app.modules.data.quality_models import DataQualityResult, RejectedRow
from app.modules.data.resource_alias_service import alias_key
from app.modules.data.staging_models import (
    StagingProjectPlan,
    StagingTrelloAction,
    TrelloListMapping,
)
from tests.conftest import REQUIRES_DB

pytestmark = REQUIRES_DB

DATA = "/api/v1/data"
ROW = {
    "feature_name": "Cuti",
    "role_label": "ROLE-BE",
    "complexity_label": "Medium",
    "priority": "1",
    "estimated_days": "3",
    "planned_start": "02/11/2026",
    "planned_finish": "04/11/2026",
    "actual_start": "",
    "actual_finish": "",
    "status_label": "Dikerjakan",
    "depends_on": "",
    "notes": "",
}


def project(client, name="SIKEP", rank=1) -> str:
    response = client.post(
        f"{DATA}/projects",
        json={
            "project_name": name,
            "process_owner": "Urusan Kepegawaian",
            "priority_rank": rank,
            "start_date": "2026-10-01",
            "target_launch_date": "2026-12-31",
            "status": "development",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["project_id"]


def member(client, name) -> str:
    response = client.post(
        f"{DATA}/resources",
        json={
            "resource_name": name,
            "primary_role_id": "ROLE-BE",
            "secondary_role_ids": [],
            "cross_role_capable": False,
            "join_date": "2024-01-01",
            "seniority": "mid",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["resource_id"]


def batch(db, project_id, rows, file_name="plan.csv") -> int:
    job = ImportJob(
        source="project_plan", trigger="manual", status="succeeded", finished_at=func.now()
    )
    db.add(job)
    db.flush()
    for number, values in enumerate(rows, start=2):
        db.add(
            StagingProjectPlan(
                import_job_id=job.job_id,
                row_number=number,
                project_id=project_id,
                file_name=file_name,
                raw=values,
                **values,
            )
        )
    db.commit()
    return job.job_id


@pytest.fixture
def setup(client, db) -> dict:
    db.execute(text("TRUNCATE audit_log, resource_alias, staging_trello_action RESTART IDENTITY"))
    db.execute(text("TRUNCATE import_job CASCADE"))
    db.commit()
    pid = project(client)
    sari = member(client, "Sari Puspitasari")
    db.execute(
        text(
            "INSERT INTO resource_alias (resource_id, source, alias, alias_key) "
            "VALUES (:r, 'project_plan', 'Sari Puspitasari', :k)"
        ),
        {"r": sari, "k": alias_key("project_plan", "Sari Puspitasari")},
    )
    rows = [
        ROW | {"task_code": "TSK-0001", "task_name": "API cuti", "pic": "Sari Puspitasari",
               "depends_on": "TSK-0002"},
        ROW | {"task_code": "TSK-0002", "task_name": "Skema cuti", "pic": "Orang Asing"},
        ROW | {"task_code": "TSK-0003", "task_name": "Rusak", "pic": "", "planned_start": "5 Nov"},
    ]  # fmt: skip
    job = batch(db, pid, rows)
    return {"project": pid, "sari": sari, "job": job, "rows": rows}


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_first_run_loads_valid_rows_and_rejects_dirty_ones(db, setup):
    report = run_project(db, setup["project"])
    db.commit()
    assert report.job_id == setup["job"]
    assert sorted(db.scalars(select(Task.task_id))) == ["TSK-0001", "TSK-0002"]  # TSK-0003 ditolak
    assert report.rejected["tasks"] == 1
    dep = db.scalar(select(TaskDependency))
    assert (dep.task_id, dep.depends_on_task_id, dep.dependency_type, dep.propagation_factor) == (
        "TSK-0001",
        "TSK-0002",
        "hard",
        1.0,
    )
    (assignment,) = db.scalars(select(Assignment))  # PIC asing ditolak (DQ-ASG-004)
    assert (assignment.task_id, assignment.resource_id, assignment.assigned_date) == (
        "TSK-0001",
        setup["sari"],
        date(2026, 11, 2),
    )
    assert report.rejected["assignments"] == 1
    assert any(p["value"] == "Orang Asing" for p in report.problems)
    task = db.get(Task, "TSK-0001")
    assert (task.status, task.phase, task.estimated_days) == ("in_progress", "be_dev", 3.0)
    assert count(db, AuditLog) == 2 + 1 + 1
    assert {a.source for a in db.scalars(select(AuditLog))} == {"etl"}
    assert db.get(ImportJob, setup["job"]).details["etl"]["inserted"]["tasks"] == 2
    # Hasil validasi tersimpan untuk laporan kualitas (DIG-146) pada job batch yang sama.
    rejected = db.scalars(
        select(RejectedRow).where(RejectedRow.job_id == setup["job"], RejectedRow.level == "tolak")
    ).all()
    assert {r.row_key for r in rejected if r.table_name == "tasks"} == {"TSK-0003"}
    assert count(db, DataQualityResult) > 0


def test_second_run_changes_nothing(db, setup):
    run_project(db, setup["project"])
    db.commit()
    audits = count(db, AuditLog)
    again = run_project(db, setup["project"])
    db.commit()
    assert dict(again.inserted) == {} and dict(again.updated) == {}
    assert again.unchanged["tasks"] == 2
    assert (count(db, Task), count(db, TaskDependency), count(db, Assignment)) == (2, 1, 1)
    assert count(db, AuditLog) == audits


def test_new_batch_updates_and_audits_changed_columns(db, setup):
    run_project(db, setup["project"])
    db.commit()
    changed = [dict(r) for r in setup["rows"]]
    changed[1]["task_name"] = "Skema cuti v2"
    batch(db, setup["project"], changed)
    report = run_project(db, setup["project"])
    db.commit()
    assert report.updated["tasks"] == 1
    assert db.get(Task, "TSK-0002").task_name == "Skema cuti v2"
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "update"))
    assert (audit.entity_id, audit.before, audit.after) == (
        "TSK-0002",
        {"task_name": "Skema cuti"},
        {"task_name": "Skema cuti v2"},
    )


def test_assignment_with_new_date_closes_old_etl_assignment(client, db, setup):
    """Review PR #61: actual_start yang baru terisi tidak meninggalkan dua assignment aktif."""
    run_project(db, setup["project"])
    db.commit()
    # Penugasan dari form (bukan buatan ETL) tidak ikut ditutup.
    budi = member(client, "Budi Santoso")
    db.add(Assignment(assignment_id="ASG-9001", task_id="TSK-0001", resource_id=budi,
                      role_in_task="ROLE-BE", assigned_date=date(2026, 11, 2)))  # fmt: skip
    db.commit()
    started = [dict(r) for r in setup["rows"]]
    started[0]["actual_start"] = "05/11/2026"
    batch(db, setup["project"], started)
    report = run_project(db, setup["project"])
    db.commit()

    periods = {
        a.assignment_id: (a.resource_id, a.assigned_date, a.released_date)
        for a in db.scalars(select(Assignment).where(Assignment.task_id == "TSK-0001"))
    }
    old, new = sorted(k for k in periods if k != "ASG-9001")
    assert periods[old] == (setup["sari"], date(2026, 11, 2), date(2026, 11, 4))
    assert periods[new] == (setup["sari"], date(2026, 11, 5), None)
    assert periods["ASG-9001"] == (budi, date(2026, 11, 2), None)
    assert report.released["assignments"] == 1
    audit = db.scalar(
        select(AuditLog).where(AuditLog.entity_id == old, AuditLog.action == "update")
    )
    assert (audit.before, audit.after) == ({"released_date": None}, {"released_date": "2026-11-04"})

    again = run_project(db, setup["project"])
    db.commit()
    assert dict(again.inserted) == {} and dict(again.updated) == {} and dict(again.released) == {}


def test_open_manual_change_is_not_overwritten(db, setup):
    run_project(db, setup["project"])
    db.commit()
    db.get(Task, "TSK-0001").status = "blocked"
    db.add(
        TaskManualChange(
            task_id="TSK-0001", field="status", old_value="in_progress", new_value="blocked",
            source="blocker",
        )
    )  # fmt: skip
    db.commit()
    report = run_project(db, setup["project"])
    db.commit()
    assert db.get(Task, "TSK-0001").status == "blocked"
    assert report.conflicts == [
        {
            "task_id": "TSK-0001",
            "field": "status",
            "current": "blocked",
            "incoming": "in_progress",
            "held_with": None,
        }
    ]


DONE = {"status_label": "Selesai", "actual_start": "02/11/2026", "actual_finish": "04/11/2026"}


def load_one(db, setup, values):
    row = ROW | {"task_code": "TSK-0001", "task_name": "API cuti", "pic": "Sari Puspitasari"}
    batch(db, setup["project"], [row | values])
    report = run_project(db, setup["project"])
    db.commit()
    db.expire_all()
    return db.get(Task, "TSK-0001"), report


def test_reopened_task_loses_dod_without_manual_change(db, setup):
    task, _ = load_one(db, setup, DONE)
    task.dod_fulfilled = True  # misalnya dari dataset, tanpa catatan perubahan manual
    db.commit()
    task, _ = load_one(db, setup, DONE)
    assert task.dod_fulfilled is True
    task, report = load_one(db, setup, {"actual_start": "02/11/2026"})
    assert (task.status, task.actual_finish, task.dod_fulfilled) == ("in_progress", None, False)
    assert report.conflicts == []


def test_manual_dod_holds_the_status_group_and_reports_held_with(client, db, setup):
    load_one(db, setup, DONE)
    response = client.patch(f"{DATA}/tasks/TSK-0001/status", json={"dod_fulfilled": True})
    assert response.status_code == 200, response.text
    task, report = load_one(db, setup, {"actual_start": "02/11/2026"})
    assert (task.status, task.dod_fulfilled) == ("done", True)
    assert {c["field"]: c["held_with"] for c in report.conflicts} == {
        "dod_fulfilled": None,
        "status": "dod_fulfilled",
        "actual_finish": "dod_fulfilled",
    }


def test_task_id_of_other_project_is_rejected_and_left_alone(client, db, setup):
    run_project(db, setup["project"])
    db.commit()
    before = {
        "task": {c.name: getattr(db.get(Task, "TSK-0001"), c.name) for c in Task.__table__.columns},
        "deps": [(d.dependency_id, d.task_id, d.depends_on_task_id)
                 for d in db.scalars(select(TaskDependency))],
        "asgs": [(a.assignment_id, a.task_id, a.resource_id, a.assigned_date)
                 for a in db.scalars(select(Assignment))],
    }  # fmt: skip
    other = project(client, "SIMPEG", rank=2)
    # Proyek B menomori task-nya sendiri mulai TSK-0001, sama dengan kode milik proyek A.
    rows = [
        ROW | {"task_code": "TSK-0001", "task_name": "Login SIMPEG", "pic": "Sari Puspitasari",
               "estimated_days": "5", "depends_on": "TSK-0009"},
        ROW | {"task_code": "TSK-0009", "task_name": "Menu SIMPEG", "pic": ""},
    ]  # fmt: skip
    job = batch(db, other, rows)

    for _ in range(2):  # jalan kedua tetap idempoten
        report = run_project(db, other)
        db.commit()
        after_task = db.get(Task, "TSK-0001")
        assert {c.name: getattr(after_task, c.name) for c in Task.__table__.columns} == (
            before["task"]
        )
        assert [(d.dependency_id, d.task_id, d.depends_on_task_id)
                for d in db.scalars(select(TaskDependency))] == before["deps"]  # fmt: skip
        assert [(a.assignment_id, a.task_id, a.resource_id, a.assigned_date)
                for a in db.scalars(select(Assignment))] == before["asgs"]  # fmt: skip
        assert db.get(Task, "TSK-0009").project_id == other
        assert report.rejected["tasks"] == 1
        assert report.skipped_parent["task_dependencies"] == 1
        assert report.skipped_parent["assignments"] == 1
        assert report.findings["DQ-TSK-014:tolak"] == 1

    (row,) = db.scalars(
        select(RejectedRow).where(RejectedRow.job_id == job, RejectedRow.table_name == "tasks")
    )
    assert (row.row_key, row.row_number, row.rule_id, row.level) == (
        "TSK-0001", 2, "DQ-TSK-014", "tolak"
    )  # fmt: skip
    assert setup["project"] in row.message


def test_run_refreshes_rli_snapshot_in_the_same_transaction(db, setup):
    view = text("SELECT * FROM resource_load_index WHERE resource_id = :r ORDER BY week_start")
    run(db, setup["project"], as_of=date(2026, 11, 4))
    db.commit()
    rows = db.execute(view, {"r": setup["sari"]}).all()
    assert rows and {r.as_of for r in rows} == {date(2026, 11, 4)}
    # TSK-0001 (2 s.d. 4 Nov) baru dimuat ETL, jadi minggu 2 Nov sudah memuat bebannya.
    week = next(r for r in rows if r.week_start == date(2026, 11, 2))
    assert week.project_load > 0


def test_run_without_batch_leaves_snapshot_alone(db, setup):
    run(db, setup["project"], as_of=date(2026, 11, 4))
    db.commit()
    before = db.execute(text("SELECT count(*), max(as_of) FROM resource_load_index")).one()
    run(db, "PRJ-999", as_of=date(2026, 11, 11))
    db.commit()
    after = db.execute(text("SELECT count(*), max(as_of) FROM resource_load_index")).one()
    assert tuple(after) == tuple(before)


def test_endpoint_runs_etl_and_needs_known_project(client, setup):
    response = client.post(f"{DATA}/etl/run", params={"project_id": setup["project"]})
    assert response.status_code == 200, response.text
    assert response.json()[0]["inserted"]["tasks"] == 2
    assert client.post(f"{DATA}/etl/run", params={"project_id": "PRJ-999"}).status_code == 404


# --- review PR #61 tanggal 9 Desember ----------------------------------------------------------


def run_etl(db, setup, rows=None):
    if rows is not None:
        batch(db, setup["project"], rows)
    report = run_project(db, setup["project"])
    db.commit()
    return report


def hand_over(client, setup, day="2026-11-04") -> str:
    """Alihkan TSK-0001 dari Sari ke Budi lewat endpoint aplikasi."""
    budi = member(client, "Budi Santoso")
    response = client.post(
        f"{DATA}/tasks/TSK-0001/takeover",
        json={"from_resource_id": setup["sari"], "to_resource_id": budi,
              "takeover_date": day},
    )  # fmt: skip
    assert response.status_code in (200, 201), response.text
    return budi


def active(db) -> list[str]:
    db.expire_all()
    return list(
        db.scalars(
            select(Assignment.resource_id).where(
                Assignment.task_id == "TSK-0001", Assignment.released_date.is_(None)
            )
        )
    )


def test_takeover_from_app_survives_rerun(client, db, setup):
    run_etl(db, setup)
    budi = hand_over(client, setup)
    for _ in range(2):
        report = run_etl(db, setup)
        assert active(db) == [budi]
        assert dict(report.inserted) == {} and dict(report.updated) == {}


@pytest.mark.parametrize("start", ["03/11/2026", "05/11/2026"])
def test_takeover_survives_actual_start_filled_later(client, db, setup, start):
    """PIC di Project Plan masih orang lama, sebelum maupun sesudah tanggal pengalihan."""
    run_etl(db, setup)
    budi = hand_over(client, setup)
    rows = [dict(r) for r in setup["rows"]]
    rows[0]["actual_start"] = start
    report = run_etl(db, setup, rows)
    assert active(db) == [budi]
    assert [c["field"] for c in report.conflicts] == ["assignments"]


def test_takeover_survives_start_date_changed_back(client, db, setup):
    """Assignment lama yang ditutup ETL tidak dibuka lagi setelah task dialihkan dari aplikasi."""
    run_etl(db, setup)
    rows = [dict(r) for r in setup["rows"]]
    rows[0]["actual_start"] = "05/11/2026"
    run_etl(db, setup, rows)  # ETL menutup assignment 2 Nov dan membuat assignment 5 Nov
    budi = hand_over(client, setup, "2026-11-09")
    for start in ("", "06/11/2026", "05/11/2026"):
        rows[0]["actual_start"] = start
        run_etl(db, setup, rows)
        assert active(db) == [budi]


def test_pic_changed_to_the_replacement_is_not_assigned_twice(client, db, setup):
    run_etl(db, setup)
    budi = hand_over(client, setup)
    db.execute(
        text(
            "INSERT INTO resource_alias (resource_id, source, alias, alias_key) "
            "VALUES (:r, 'project_plan', 'Budi Santoso', :k)"
        ),
        {"r": budi, "k": alias_key("project_plan", "Budi Santoso")},
    )
    rows = [dict(r) for r in setup["rows"]]
    rows[0]["pic"] = "Budi Santoso"
    run_etl(db, setup, rows)
    assert active(db) == [budi]


def test_assignment_closed_by_etl_can_be_reopened_by_etl(db, setup):
    run_etl(db, setup)
    started = [dict(r) for r in setup["rows"]]
    started[0]["actual_start"] = "05/11/2026"
    run_etl(db, setup, started)
    run_etl(db, setup, setup["rows"])  # tanggal dikosongkan lagi di Project Plan
    assert active(db) == [setup["sari"]]
    again = run_etl(db, setup)
    assert dict(again.inserted) == {} and dict(again.updated) == {} and dict(again.released) == {}


def dependency_pairs(db) -> set[tuple[str, str]]:
    db.expire_all()
    return {(d.task_id, d.depends_on_task_id) for d in db.scalars(select(TaskDependency))}


def test_reversed_dependency_replaces_the_old_one(db, setup):
    run_etl(db, setup)
    rows = [dict(r) for r in setup["rows"]]
    rows[0]["depends_on"], rows[1]["depends_on"] = "", "TSK-0001"
    report = run_etl(db, setup, rows)
    assert dependency_pairs(db) == {("TSK-0002", "TSK-0001")}
    assert report.deleted["task_dependencies"] == 1
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "delete"))
    assert (audit.entity, audit.source) == ("task_dependencies", "etl")
    assert (audit.before["task_id"], audit.before["depends_on_task_id"]) == ("TSK-0001", "TSK-0002")
    again = run_etl(db, setup)
    assert dict(again.inserted) == {} and dict(again.deleted) == {}


def test_dependency_not_made_by_etl_is_kept(db, setup):
    rows = [dict(r, depends_on="") for r in setup["rows"]]
    run_etl(db, setup, rows)
    db.add(TaskDependency(dependency_id="DEP-901", task_id="TSK-0002",
                          depends_on_task_id="TSK-0001", dependency_type="soft",
                          propagation_factor=0.3))  # fmt: skip
    db.commit()
    run_etl(db, setup, rows)
    assert dependency_pairs(db) == {("TSK-0002", "TSK-0001")}


def test_dependency_of_task_missing_from_batch_is_kept(db, setup):
    run_etl(db, setup)
    run_etl(db, setup, [dict(setup["rows"][1])])  # TSK-0001 tidak ada di batch baru
    assert dependency_pairs(db) == {("TSK-0001", "TSK-0002")}


# --- DIG-247: nilai Project Plan yang tidak terbaca --------------------------------------------

UNREADABLE = ROW | {"task_code": "TSK-0009", "task_name": "Uji", "pic": "Sari Puspitasari"}
DONE_ROW = {"status_label": "Selesai", "actual_start": "02/11/2026", "actual_finish": "05/11/2026"}


def rejected_findings(db, job_id) -> set[tuple]:
    rows = db.scalars(select(RejectedRow).where(RejectedRow.job_id == job_id))
    return {(r.table_name, r.column_name, r.rule_id, r.characteristic, r.value) for r in rows}


def violated(db, job_id) -> dict[str, int]:
    rows = db.scalars(select(DataQualityResult).where(DataQualityResult.job_id == job_id))
    return {r.rule_id: r.violated for r in rows if r.violated}


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"planned_start": "11/9/26"}, {("planned_start", "DQ-TSK-007", "11/9/26")}),
        ({"planned_start": "2026-11-03"}, {("planned_start", "DQ-TSK-007", "2026-11-03")}),
        ({"status_label": "Beres"}, {("status", "DQ-TSK-003", "Beres")}),
        (
            {"estimated_days": "lima", "priority": "tinggi"},
            {("estimated_days", "DQ-TSK-008", "lima"), ("priority_rank", "DQ-TSK-008", "tinggi")},
        ),
        ({"complexity_label": "Sulit"}, {("complexity_id", "DQ-TSK-004", "Sulit")}),
        # Peran tidak dikenal: phase dan role_in_task kosong hanya akibatnya.
        ({"role_label": "Bekend"}, {("required_role_id", "DQ-TSK-004", "Bekend")}),
        # assigned_date kosong hanya akibat planned_start yang tidak terbaca.
        ({"planned_start": "9 Nov 2026"}, {("planned_start", "DQ-TSK-007", "9 Nov 2026")}),
        # Bukan DQ-TSK-011 "actual_start kosong".
        (DONE_ROW | {"actual_start": "2 Nov"}, {("actual_start", "DQ-TSK-007", "2 Nov")}),
        # Sebelumnya dimuat dengan actual_finish kosong tanpa temuan.
        (DONE_ROW | {"actual_finish": "6 Nov"}, {("actual_finish", "DQ-TSK-007", "6 Nov")}),
    ],
)
def test_unreadable_value_is_reported_by_its_own_rule(db, setup, changes, expected):
    job = batch(db, setup["project"], [UNREADABLE | changes])
    report = run_project(db, setup["project"])
    db.commit()
    assert db.get(Task, "TSK-0009") is None
    found = rejected_findings(db, job)
    assert found == {("tasks", c, rule, "consistency", v) for c, rule, v in expected}
    derived = ("DQ-TSK-001", "DQ-TSK-011", "DQ-ASG-")
    assert not any(key.startswith(derived) for key in report.findings)
    rules = {rule for _, rule, _ in expected}
    assert violated(db, job) == {rule: 1 for rule in rules}
    assert sum(report.findings.values()) == len(expected)
    assert report.rejected["tasks"] == 1


def test_unreadable_status_filled_from_trello_is_not_rejected(db, setup):
    db.execute(text("TRUNCATE trello_list_mapping"))
    board, doing = "b" * 24, "2" * 24
    db.add(TrelloListMapping(board_id=board, list_id=doing, list_name="Doing",
                             status="in_progress"))  # fmt: skip
    db.add(
        StagingTrelloAction(
            action_id="a" * 24, action_type="updateCard",
            action_date=datetime(2026, 11, 2, 9, tzinfo=UTC), board_id=board, card_id="d" * 24,
            card_name="TSK-0009 Uji", list_before_id=None, list_after_id=doing, raw={},
        )
    )  # fmt: skip
    db.commit()
    job = batch(db, setup["project"], [UNREADABLE | {"status_label": "Beres"}])
    run_project(db, setup["project"])
    db.commit()
    assert db.get(Task, "TSK-0009").status == "in_progress"
    assert rejected_findings(db, job) == set()


def test_iso_date_in_xlsx_is_accepted(db, setup):
    iso = {"planned_start": "2026-11-03", "planned_finish": "2026-11-04"}
    job = batch(db, setup["project"], [UNREADABLE | iso], file_name="plan.xlsx")
    run_project(db, setup["project"])
    db.commit()
    assert db.get(Task, "TSK-0009").planned_start == date(2026, 11, 3)
    assert rejected_findings(db, job) == set()


def test_blank_required_value_is_still_completeness(db, setup):
    job = batch(db, setup["project"], [UNREADABLE | {"planned_start": ""}])
    run_project(db, setup["project"])
    db.commit()
    blank = ("tasks", "planned_start", "DQ-TSK-001", "completeness", "")
    assert blank in rejected_findings(db, job)


def test_unreadable_date_of_loaded_task_keeps_old_values(db, setup):
    first = run_project(db, setup["project"])
    db.commit()
    rows = [dict(r) for r in setup["rows"]]
    rows[0]["planned_start"] = "3 Nov"
    batch(db, setup["project"], rows)
    report = run_project(db, setup["project"])
    db.commit()
    db.expire_all()
    assert db.get(Task, "TSK-0001").planned_start == date(2026, 11, 2)
    (assignment,) = db.scalars(select(Assignment).where(Assignment.task_id == "TSK-0001"))
    assert assignment.assigned_date == date(2026, 11, 2)
    assert report.skipped_parent["assignments"] == 1
    # Hanya PIC "Orang Asing" yang belum dipetakan, sama dengan jalan pertama.
    assert report.findings["DQ-ASG-004:tolak"] == first.findings["DQ-ASG-004:tolak"] == 1
    assert "DQ-ASG-001:tolak" not in report.findings


# --- DIG-252: PIC yang belum dipetakan ----------------------------------------------------------

UNMAPPED_PIC = ("assignments", "resource_id", "DQ-ASG-004", "consistency", "Orang Asing")


def test_unmapped_pic_is_reported_as_unknown_reference(db, setup):
    job = batch(db, setup["project"], [UNREADABLE | {"pic": "Orang Asing"}])
    report = run_project(db, setup["project"])
    db.commit()
    assert rejected_findings(db, job) == {UNMAPPED_PIC}
    assert violated(db, job) == {"DQ-ASG-004": 1}
    assert report.rejected["assignments"] == 1
    assert db.get(Task, "TSK-0009") is not None  # task tetap dimuat
    assert count(db, Assignment) == 0


def test_unmapped_pic_with_unreadable_date_reports_both_causes_only(db, setup):
    job = batch(
        db, setup["project"], [UNREADABLE | {"pic": "Orang Asing", "planned_start": "9 Nov 2026"}]
    )
    run_project(db, setup["project"])
    db.commit()
    date_finding = ("tasks", "planned_start", "DQ-TSK-007", "consistency", "9 Nov 2026")
    assert rejected_findings(db, job) == {UNMAPPED_PIC, date_finding}


def test_unmapped_pic_replaced_by_trello_member_is_not_reported(db, setup):
    trello_member = "e" * 24
    db.execute(
        text(
            "INSERT INTO resource_alias (resource_id, source, alias, alias_key) "
            "VALUES (:r, 'trello', :m, :m)"
        ),
        {"r": setup["sari"], "m": trello_member},
    )
    db.add(
        StagingTrelloAction(
            action_id="a" * 24, action_type="addMemberToCard",
            action_date=datetime(2026, 11, 2, 9, tzinfo=UTC), board_id="b" * 24, card_id="d" * 24,
            card_name="TSK-0009 Uji", list_before_id=None, list_after_id=None,
            raw={"data": {"idMember": trello_member}},
        )
    )  # fmt: skip
    db.commit()
    job = batch(db, setup["project"], [UNREADABLE | {"pic": "Orang Asing"}])
    run_project(db, setup["project"])
    db.commit()
    assert rejected_findings(db, job) == set()
    assert db.scalars(select(Assignment.resource_id)).all() == [setup["sari"]]


# --- DIG-253: dependency yang tidak terbaca -----------------------------------------------------


@pytest.mark.parametrize(
    ("text_", "expected"),
    [
        ("TSK-0001 (medium)", {("dependency_type", "DQ-DEP-003", "TSK-0001 (medium)")}),
        # Teks tidak terbaca: DQ-DEP-004 hanya akibatnya, jadi tidak dilaporkan.
        ("TSK-0001 hard", {("dependency_type", "DQ-DEP-003", "TSK-0001 hard")}),
        # Kode terbaca tetapi task-nya tidak ada: dua kesalahan yang berbeda.
        (
            "TSK-0777 (medium)",
            {
                ("dependency_type", "DQ-DEP-003", "TSK-0777 (medium)"),
                ("depends_on_task_id", "DQ-DEP-004", "TSK-0777"),
            },
        ),
        ("TSK-0777 (hard)", {("depends_on_task_id", "DQ-DEP-004", "TSK-0777")}),
    ],
)
def test_unreadable_dependency_is_reported_without_blocking_its_neighbour(
    db, setup, text_, expected
):
    rows = [dict(r, depends_on="") for r in setup["rows"][:2]]
    job = batch(
        db, setup["project"], [*rows, UNREADABLE | {"depends_on": f"{text_}; TSK-0002 (soft)"}]
    )
    report = run_project(db, setup["project"])
    db.commit()
    found = {f for f in rejected_findings(db, job) if f[0] == "task_dependencies"}
    assert found == {("task_dependencies", c, rule, "consistency", v) for c, rule, v in expected}
    assert report.rejected["task_dependencies"] == 1
    # Dependency lain di baris yang sama tetap dimuat.
    assert dependency_pairs(db) == {("TSK-0009", "TSK-0002")}
