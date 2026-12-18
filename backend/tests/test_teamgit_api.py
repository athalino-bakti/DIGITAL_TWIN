"""DIG-27: unggah git log ke staging_commit, kualitas data, dan pengaitan penulis (PostgreSQL)."""

from datetime import date

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DataError

from app.modules.data import teamgit_router
from app.modules.data.commit_models import StagingCommit
from app.modules.data.import_job_models import ImportJob
from app.modules.data.models import Task
from app.modules.data.quality.commits import staged_rows, validate_commits
from app.modules.data.quality.currentness import measure
from app.modules.data.quality_models import RejectedRow
from synthetic.dirty import write_dirty
from synthetic.raw_sources import format_git_log, git_commits
from synthetic.world import build_world
from tests.conftest import REQUIRES_DB
from tests.test_data_privacy import EMAIL_SHOWN
from tests.test_heatmap_api import member, project
from tests.test_teamgit_parser import HASH, OTHER, block

pytestmark = REQUIRES_DB

DATA = "/api/v1/data"
URL = f"{DATA}/imports/teamgit"


@pytest.fixture(autouse=True)
def clean(client, db):
    db.execute(text("TRUNCATE import_job, staging_commit, resource_alias CASCADE"))
    db.commit()


def upload(client, content, name="PRJ-001.log", **form):
    data = content.encode() if isinstance(content, str) else content
    return client.post(URL, files={"file": (name, data)}, data=form)


def apply(client, content, name="PRJ-001.log", **form) -> dict:
    response = upload(client, content, name, dry_run="false", **form)
    assert response.status_code == 200, response.text
    return response.json()


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def rules(body) -> dict[str, int]:
    return {rule["rule_id"]: rule["violated"] for rule in body["rules"]}


def test_dry_run_writes_nothing_and_masks_emails(client, db):
    log = block(author="sari@devti.example <sari@devti.example>",
                message="feat: lapor ke budi@devti.example [TSK-0012]")  # fmt: skip
    response = upload(client, log)
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["dry_run"], body["applied"], body["job_id"]) == (True, False, None)
    assert (body["repository"], body["project_id"], body["with_task_code"]) == (
        "PRJ-001", "PRJ-001", 1,
    )  # fmt: skip
    assert body["preview"][0]["author"] == "s***@devti.example"
    assert not EMAIL_SHOWN.search(response.text)
    assert (count(db, StagingCommit), count(db, ImportJob)) == (0, 0)


def test_repository_and_project_from_parameters_or_empty(client):
    body = upload(client, block(), "siakad.txt").json()
    assert (body["repository"], body["project_id"]) == ("siakad", None)
    body = upload(client, block(), "siakad.txt", repository=" devti/siakad ", project_id="PRJ-002")
    assert (body.json()["repository"], body.json()["project_id"]) == ("devti/siakad", "PRJ-002")


@pytest.mark.parametrize(
    ("name", "content", "form"),
    [
        ("PRJ-001.csv", block(), {}),
        ("PRJ-001.log", "bukan git log", {}),
        ("PRJ-001.log", block(), {"project_id": "X-1"}),
    ],
)
def test_invalid_upload_is_422(client, db, name, content, form):
    assert upload(client, content, name, dry_run="false", **form).status_code == 422
    assert count(db, ImportJob) == 0


def test_file_over_the_limit_is_413(client, monkeypatch):
    monkeypatch.setattr(teamgit_router, "MAX_BYTES", 10)
    assert upload(client, block()).status_code == 413


def test_reupload_and_overlap_only_add_new_commits(client, db):
    first = apply(client, block(HASH))
    assert (first["applied"], first["rows_written"], first["already_present"]) == (True, 1, 0)
    again = apply(client, block(HASH) + "\n" + block(OTHER))
    assert (again["rows_written"], again["already_present"]) == (1, 1)
    jobs = dict(db.execute(select(StagingCommit.commit_hash, StagingCommit.import_job_id)).all())
    assert jobs == {HASH: first["job_id"], OTHER: again["job_id"]}
    # Repositori lain boleh memuat commit yang sama (fork).
    assert apply(client, block(HASH), "siakad.log")["rows_written"] == 1

    db.execute(text("DELETE FROM import_job WHERE job_id = :j"), {"j": first["job_id"]})
    db.commit()
    db.expire_all()
    assert db.get(StagingCommit, ("PRJ-001", HASH)).import_job_id is None


def test_file_with_only_broken_blocks_fails_the_job(client, db):
    response = upload(client, block(date="kemarin"), dry_run="false")
    assert response.status_code == 422
    assert db.scalar(select(ImportJob.status)) == "failed"
    assert count(db, StagingCommit) == 0


def test_database_error_does_not_leak_emails(client, db, monkeypatch):
    def fail(*args):
        raise DataError("INSERT", {}, Exception("Failing row contains (sari@devti.example)"))

    monkeypatch.setattr(teamgit_router, "save_commits", fail)
    response = upload(client, block(), dry_run="false")
    assert response.status_code == 422
    stored = db.scalar(select(ImportJob.error))
    assert "s***@devti.example" in stored
    assert not EMAIL_SHOWN.search(stored) and not EMAIL_SHOWN.search(response.text)


def test_broken_email_is_masked_in_the_quality_report(client, db):
    log = block(HASH) + "\n" + block(OTHER, author="Budi <budi.santoso@localhost>")
    body = apply(client, log)
    assert (body["valid_commits"], body["rejected_blocks"], body["rows_written"]) == (1, 1, 1)
    row = db.scalar(select(RejectedRow).where(RejectedRow.rule_id == "DQ-GIT-004"))
    assert (row.level, row.value, row.row_key) == ("tolak", "b***@localhost", OTHER)


def test_branch_code_and_other_project_are_flagged(client, db):
    own, other = project(client, "SIKEP", 1), project(client, "SIMAK", 2)
    db.add(
        Task(task_id="TSK-0012", project_id=other, feature_name="A", task_name="A",
             required_role_id="ROLE-BE", complexity_id="CX-M", priority_rank=1, estimated_days=2,
             phase="be_dev", planned_start=date(2026, 11, 2), planned_finish=date(2026, 11, 3),
             status="not_started")
    )  # fmt: skip
    db.commit()
    log = block(message="login", ref="\trefs/heads/feat/TSK-0012-login")
    found = rules(upload(client, log, project_id=own).json())
    assert found == {"DQ-GIT-007": 1, "DQ-GIT-009": 1, "DQ-GIT-010": 1}


def test_synthetic_logs_import_completely(client, db):
    world = build_world(42, date(2026, 11, 6))
    for project_id, entries in git_commits(world).items():
        apply(client, format_git_log(entries), f"{project_id}.log")
    assert count(db, StagingCommit) == 361
    tagged = select(func.count()).where(StagingCommit.task_code.is_not(None))
    assert db.scalar(tagged) == 313
    teamgit = next(r for r in measure(db, date(2026, 11, 6)) if r["source"] == "teamgit")
    assert teamgit["newest_source_at"] is not None and teamgit["data_age_days"] >= 0


def test_dirty_logs_are_flagged_and_aliases_apply_without_reimport(client, db, tmp_path):
    """Delapan cacat git seed 42: satu email berbeda dan satu TSK-9999 per repositori."""
    world = build_world(42, date(2026, 11, 6))
    write_dirty(world, tmp_path)
    jobs = []
    for path in sorted((tmp_path / "raw" / "git").glob("*.log")):
        jobs.append(apply(client, path.read_bytes(), path.name)["job_id"])
    assert len(jobs) == 4
    unknown = select(func.count()).where(RejectedRow.value == "TSK-9999")
    assert db.scalar(unknown) == 4

    emails = set(db.scalars(select(func.lower(StagingCommit.author_email))))
    url = f"{DATA}/resource-aliases"
    listed = client.get(f"{url}/unmapped", params={"source": "teamgit"})
    assert len(listed.json()) == len(emails)
    for number, item in enumerate(listed.json()):
        person = member(client, f"Anggota {number}")
        body = {key: item[key] for key in ("source", "alias", "alias_ref")} | {
            "resource_id": person
        }
        assert client.post(url, json=body).status_code == 201
    assert client.get(f"{url}/unmapped", params={"source": "teamgit"}).json() == []
    report = validate_commits(db, staged_rows(db))
    assert not [f for f in report.findings if f.rule_id == "DQ-GIT-007"]
    assert [f for f in report.findings if f.rule_id == "DQ-GIT-006"]

    # Tidak ada surel utuh di mana pun yang dibaca klien.
    for job_id in jobs:
        for path in ("rejected-rows", "rejected-rows.csv"):
            shown = client.get(f"{DATA}/quality/{path}", params={"job_id": job_id})
            assert shown.status_code == 200, shown.text
            assert "***@" in shown.text and not EMAIL_SHOWN.search(shown.text)
    assert not EMAIL_SHOWN.search(listed.text)
