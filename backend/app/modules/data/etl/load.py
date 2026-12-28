"""ETL staging ke D-05, D-06, D-07: validasi kandidat dan upsert idempoten (DIG-134, story DIG-29).

Alur per proyek (RANCANGAN_ETL_DIG-29.md bagian 3):
1. Baca batch Project Plan dari job `project_plan` sukses terakhir proyek itu, semua aksi Trello,
   `trello_list_mapping`, D-03, D-04, dan `resource_alias`.
2. Normalisasi (DIG-130), identitas (DIG-131), riwayat Trello (DIG-132), assignment (DIG-133).
3. Beri ID: pasangan dependensi dan assignment yang sudah ada memakai ID lamanya, sisanya ID baru.
4. Validasi dengan aturan DIG-31 yang sama, atas kandidat ditambah tabel rujukan dari basis data.
   Baris dengan temuan `tolak` tidak dimuat; `peringatan` tetap dimuat.
5. Upsert. Kolom task yang masih punya perubahan manual terbuka (`task_manual_change`, DIG-162)
   tidak ditimpa dan dilaporkan sebagai konflik; yang sudah sama ditutup `caught_up`. Setiap insert
   dan update dicatat `record_audit(source="etl", import_job_id=job)`.

Idempoten: menjalankan ulang pada data yang sama tidak menulis apa pun, karena ID lama dipakai
ulang dan `record_audit` melewati update tanpa beda. Task dan assignment yang hilang dari Project
Plan tidak dihapus (penghapusan butuh keputusan manusia). Dependensi buatan ETL yang tidak lagi
ditulis di baris task-nya dihapus dan dicatat di `audit_log`. Tidak commit.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.modules.data.quality.rules  # noqa: F401  (mendaftarkan aturan DIG-31)
from app.modules.auth.models import AppUser
from app.modules.data.audit import record_audit
from app.modules.data.audit_models import AuditLog
from app.modules.data.etl.assignments import ADD, REMOVE, MemberEvent, merge_assignments
from app.modules.data.etl.history import apply_history, derive_history
from app.modules.data.etl.identity import load_alias_index, resolve_plan_assignments
from app.modules.data.etl.normalize import (
    Candidates,
    PlanRow,
    Problem,
    TrelloMove,
    build_candidates,
    card_states,
    label_index,
)
from app.modules.data.import_job_models import ImportJob
from app.modules.data.manual_change import kept_values, merge_task_import, open_changes, settle
from app.modules.data.models import Assignment, ComplexityLevel, Role, Task, TaskDependency
from app.modules.data.quality.engine import (
    RULES,
    TOLAK,
    Context,
    Finding,
    Hit,
    RuleSummary,
    SourceRow,
)
from app.modules.data.quality.engine import Report as QualityReport
from app.modules.data.quality.rules import EXISTING_TASKS
from app.modules.data.quality.sources import read_database
from app.modules.data.quality.store import save_report
from app.modules.data.service import next_id
from app.modules.data.staging_models import (
    StagingProjectPlan,
    StagingTrelloAction,
    TrelloListMapping,
)
from app.modules.digital_twin import rli_snapshot

LOADED = ("tasks", "task_dependencies", "assignments")
SOURCE = "project_plan"
PLAN_COLUMNS = (
    "task_code", "feature_name", "task_name", "role_label", "pic", "complexity_label",
    "priority", "estimated_days", "planned_start", "planned_finish", "actual_start",
    "actual_finish", "status_label", "depends_on", "notes",
)  # fmt: skip
DATES = {"planned_start", "planned_finish", "actual_start", "actual_finish", "assigned_date",
         "released_date"}  # fmt: skip
INTEGERS = {"priority_rank", "qa_reject_count"}
FLOATS = {"estimated_days", "propagation_factor"}
BOOLEANS = {"dod_fulfilled", "is_takeover"}
SAMPLE = 50  # jumlah masalah dan temuan yang disimpan per job, supaya details tetap kecil


@dataclass
class EtlReport:
    project_id: str
    job_id: int | None
    plan_rows: int = 0
    inserted: Counter = field(default_factory=Counter)
    updated: Counter = field(default_factory=Counter)
    unchanged: Counter = field(default_factory=Counter)
    rejected: Counter = field(default_factory=Counter)
    skipped_parent: Counter = field(default_factory=Counter)
    released: Counter = field(default_factory=Counter)
    deleted: Counter = field(default_factory=Counter)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    problems: list[dict[str, Any]] = field(default_factory=list)
    findings: Counter = field(default_factory=Counter)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["problems"] = data["problems"][:SAMPLE]
        data["problem_count"] = len(self.problems)
        for key in ("inserted", "updated", "unchanged", "rejected", "skipped_parent", "released",
                    "deleted", "findings"):  # fmt: skip
            data[key] = dict(getattr(self, key))
        return data


# --- baca staging ---------------------------------------------------------------------------


def latest_plan_job(db: Session, project_id: str) -> int | None:
    return db.scalar(
        select(ImportJob.job_id)
        .join(StagingProjectPlan, StagingProjectPlan.import_job_id == ImportJob.job_id)
        .where(StagingProjectPlan.project_id == project_id, ImportJob.status == "succeeded")
        .order_by(ImportJob.job_id.desc())
        .limit(1)
    )


def plan_projects(db: Session) -> list[str]:
    return sorted(set(db.scalars(select(StagingProjectPlan.project_id))))


def read_plan(db: Session, job_id: int) -> list[PlanRow]:
    rows = db.scalars(
        select(StagingProjectPlan)
        .where(StagingProjectPlan.import_job_id == job_id)
        .order_by(StagingProjectPlan.row_number)
    )
    return [
        PlanRow(
            r.row_number,
            r.project_id,
            {c: getattr(r, c) for c in PLAN_COLUMNS},
            r.imported_at,
            r.file_name,
        )
        for r in rows
    ]


def read_trello(db: Session) -> tuple[list[TrelloMove], list[MemberEvent]]:
    moves, members = [], []
    for action in db.scalars(select(StagingTrelloAction).order_by(StagingTrelloAction.action_date)):
        if action.list_after_id:
            moves.append(
                TrelloMove(
                    action.card_name, action.board_id, action.list_after_id, action.action_date
                )
            )
        if action.action_type in (ADD, REMOVE):
            data = action.raw.get("data") or {}
            member = action.raw.get("member") or data.get("member") or {}
            members.append(
                MemberEvent(
                    action.card_name,
                    action.action_type,
                    data.get("idMember") or member.get("id"),
                    member.get("username") or member.get("fullName") or member.get("name"),
                    action.action_date,
                )
            )
    return moves, members


def read_mapping(db: Session) -> dict[tuple[str, str], tuple[str | None, str | None]]:
    return {
        (m.board_id, m.list_id): (m.status, m.phase) for m in db.scalars(select(TrelloListMapping))
    }


def build(db: Session, plan: list[PlanRow]) -> Candidates:
    moves, members = read_trello(db)
    mapping = read_mapping(db)
    roles = label_index(db.execute(select(Role.role_id, Role.role_name)).tuples())
    levels = label_index(
        db.execute(select(ComplexityLevel.complexity_id, ComplexityLevel.complexity_name)).tuples()
    )
    aliases = load_alias_index(db)
    candidates = build_candidates(plan, card_states(moves, mapping), roles, levels)
    candidates = resolve_plan_assignments(candidates, aliases)
    candidates = apply_history(candidates, derive_history(moves, mapping))
    return merge_assignments(candidates, members, aliases)


# --- ID dan validasi ------------------------------------------------------------------------


def assign_ids(db: Session, candidates: Candidates) -> Candidates:
    """Isi `dependency_id` dan `assignment_id`: ID lama untuk baris yang sama, sisanya ID baru."""
    db.flush()  # SessionLocal tanpa autoflush: baris proyek sebelumnya harus terlihat di sini
    deps = {
        (d.task_id, d.depends_on_task_id): d.dependency_id
        for d in db.scalars(select(TaskDependency))
    }
    used_deps = list(deps.values())
    assignments = {
        (a.task_id, a.resource_id, a.assigned_date.isoformat()): a.assignment_id
        for a in db.scalars(select(Assignment))
    }
    used_asg = list(assignments.values())

    dep_rows = []
    for row in candidates.tables["task_dependencies"]:
        key = (row.values["task_id"], row.values["depends_on_task_id"])
        dep_id = deps.get(key)
        if dep_id is None:
            dep_id = deps[key] = next_id(used_deps, "DEP")
            used_deps.append(dep_id)
        dep_rows.append(SourceRow(row.number, dep_id, {**row.values, "dependency_id": dep_id}))

    asg_rows = []
    for row in candidates.tables["assignments"]:
        values = dict(row.values)
        values.pop("pic", None)
        asg_id = ""
        if values["resource_id"] and values["assigned_date"]:
            key = (values["task_id"], values["resource_id"], values["assigned_date"])
            asg_id = assignments.get(key) or ""
            if not asg_id:
                asg_id = assignments[key] = next_id(used_asg, "ASG", width=4)
                used_asg.append(asg_id)
        values["assignment_id"] = asg_id
        asg_rows.append(SourceRow(row.number, asg_id or None, values))

    tables = {**candidates.tables, "task_dependencies": dep_rows, "assignments": asg_rows}
    return Candidates(tables=tables, problems=list(candidates.problems))


# DIG-247: nilai Project Plan yang tidak terbaca dikosongkan normalisasi (DIG-130) dan dicatat
# sebagai `Problem`. Temuannya memakai aturan format atau rujukan kolom itu, bukan DQ-TSK-001.
UNREADABLE_RULE = {
    "planned_start": "DQ-TSK-007", "planned_finish": "DQ-TSK-007",
    "actual_start": "DQ-TSK-007", "actual_finish": "DQ-TSK-007",
    "status": "DQ-TSK-003",
    "priority_rank": "DQ-TSK-008", "estimated_days": "DQ-TSK-008",
    "required_role_id": "DQ-TSK-004", "complexity_id": "DQ-TSK-004",
}  # fmt: skip


def unreadable_values(candidates: Candidates) -> dict[int, dict[str, Problem]]:
    """{nomor baris: {kolom: Problem}} untuk nilai Project Plan yang tidak terbaca.

    Kolom yang sudah terisi dari sumber lain (status dari kartu Trello, `actual_start` dari
    riwayat Trello) dilewati, karena nilai kandidatnya sah dan barisnya tidak perlu ditolak.
    """
    tasks = {row.number: row for row in candidates.tables["tasks"]}
    found: dict[int, dict[str, Problem]] = {}
    for problem in candidates.problems:
        row = tasks.get(problem.row)
        if problem.source != SOURCE or problem.column not in UNREADABLE_RULE or row is None:
            continue
        if not row.values.get(problem.column):
            found.setdefault(problem.row, {})[problem.column] = problem
    return found


def derived_hit(rule_id: str, row: SourceRow, column: str | None, unreadable) -> bool:
    """Temuan yang hanya akibat nilai tidak terbaca di baris Project Plan yang sama."""
    columns = unreadable.get(row.number, {}) if row.number is not None else {}
    if not columns:
        return False
    if rule_id == "DQ-TSK-001":
        return column in columns or (column == "phase" and "required_role_id" in columns)
    if rule_id == "DQ-TSK-011":
        return "actual_start" in columns
    if rule_id == "DQ-ASG-001":
        if column == "role_in_task":
            return "required_role_id" in columns
        if column in ("assigned_date", "assignment_id"):  # ID dibuat dari tanggal (assign_ids)
            return "actual_start" in columns or "planned_start" in columns
    return False


def unknown_references(candidates: Candidates) -> dict[int, tuple[str, Hit]]:
    """{id() baris: (aturan, temuan)} untuk PIC Project Plan yang belum dipetakan (DIG-252) dan
    dependency yang teks atau tipenya tidak terbaca (DIG-253).

    `merge_assignments` sudah membuang Problem PIC yang penugasannya diganti riwayat Trello.
    """
    pics = {
        p.row: p for p in candidates.problems if p.source == SOURCE and p.column == "resource_id"
    }
    deps = {(p.row, p.value): p for p in candidates.problems if p.column == "task_dependencies"}
    found = {
        id(row): ("DQ-ASG-004", Hit(row, "resource_id", pic.value, pic.message))
        for row in candidates.tables["assignments"]
        if (pic := pics.get(row.number))
    }
    for row in candidates.tables["task_dependencies"]:
        if dep := deps.get((row.number, row.values["depends_on"])):
            found[id(row)] = ("DQ-DEP-003", Hit(row, "dependency_type", dep.value, dep.message))
    return found


def unknown_derived(rule_id: str, hit: Hit, unknown: dict[int, tuple[str, Hit]]) -> bool:
    """Temuan yang hanya akibat rujukan tidak dikenal di baris yang sama."""
    if id(hit.row) not in unknown:
        return False
    if rule_id == "DQ-ASG-001":
        return hit.column in ("resource_id", "assignment_id")
    if rule_id == "DQ-DEP-001":
        return hit.column in ("dependency_type", "propagation_factor")
    # Teks yang tidak terbaca dipakai utuh sebagai kode tujuan, jadi pasti tidak ada di tasks.
    return rule_id == "DQ-DEP-004" and hit.value == hit.row.values["depends_on"]


def validate(
    db: Session, candidates: Candidates, report: EtlReport
) -> tuple[set[int], set[int], QualityReport]:
    """(id() baris bertemuan `tolak`, id() assignment yang induknya ditolak, laporan kualitas).

    Aturan DIG-31 dipanggil per baris, bukan lewat `run_rules`, karena `Finding` tidak membawa
    identitas baris (assignment dari Trello tidak punya nomor baris maupun kunci).
    Task yang sudah ada ikut di konteks (`EXISTING_TASKS`) supaya DQ-TSK-014 bisa menolak
    `task_id` milik proyek lain sebelum upsert.

    Nilai Project Plan yang tidak terbaca (DIG-247) dilaporkan dengan aturan `UNREADABLE_RULE`
    beserta nilai aslinya, dan temuan "kosong" yang hanya akibatnya dibuang. Assignment yang
    kehilangan peran atau tanggal karena itu tidak dimuat, dan dihitung `skipped_parent`.
    Rujukan yang tidak dikenal (`unknown_references`) dilaporkan dengan cara yang sama.
    """
    database = read_database(db)
    tables = {**database, **candidates.tables, EXISTING_TASKS: database["tasks"]}
    context = Context(tables)
    unreadable = unreadable_values(candidates)
    unknown = unknown_references(candidates)
    task_rows = {row.number: row for row in candidates.tables["tasks"]}
    rejected: set[int] = set()
    skipped: set[int] = set()
    quality = QualityReport(SOURCE)
    for rule in RULES.values():
        if rule.check is None or rule.table not in LOADED:
            continue
        rows = tables[rule.table]
        hits = []
        for hit in rule.check(rows, context):
            if derived_hit(rule.rule_id, hit.row, hit.column, unreadable):
                if rule.table == "assignments":
                    skipped.add(id(hit.row))
                continue
            if not unknown_derived(rule.rule_id, hit, unknown):
                hits.append(hit)
        hits.extend(hit for rule_id, hit in unknown.values() if rule_id == rule.rule_id)
        if rule.table == "tasks":
            for number, columns in unreadable.items():
                for column, problem in columns.items():
                    if UNREADABLE_RULE[column] == rule.rule_id:
                        hits.append(Hit(task_rows[number], column, problem.value, problem.message))
        for hit in hits:
            report.findings[f"{rule.rule_id}:{rule.level}"] += 1
            if rule.level == TOLAK:
                rejected.add(id(hit.row))
            quality.findings.append(
                Finding(rule.rule_id, rule.characteristic, rule.level, SOURCE, rule.table,
                        hit.row.number, hit.row.key, hit.column, hit.value, hit.message)
            )  # fmt: skip
        quality.summaries.append(
            RuleSummary(rule.rule_id, SOURCE, rule.table, rule.characteristic, rule.level,
                        rule.text, checked=len(rows), violated=len({id(h.row) for h in hits}))
        )  # fmt: skip
    return rejected, skipped - rejected, quality


# --- upsert ---------------------------------------------------------------------------------


def typed(values: dict[str, str], columns: Iterable[str]) -> dict[str, Any]:
    """Teks kontrak ke tipe Python kolom model."""
    result: dict[str, Any] = {}
    for column in columns:
        text = values.get(column, "")
        if column in DATES:
            result[column] = date.fromisoformat(text) if text else None
        elif column in INTEGERS:
            result[column] = int(text) if text else None
        elif column in FLOATS:
            result[column] = float(text) if text else None
        elif column in BOOLEANS:
            result[column] = text == "true"
        else:
            result[column] = text or None
    return result


TASK_COLUMNS = [c.name for c in Task.__table__.columns if c.name != "task_id"]
DEP_COLUMNS = [c.name for c in TaskDependency.__table__.columns if c.name != "dependency_id"]
ASG_COLUMNS = [c.name for c in Assignment.__table__.columns if c.name != "assignment_id"]


def _audit(db, action, entity, entity_id, job_id, before=None, after=None):
    record_audit(
        db, action=action, entity=entity, entity_id=entity_id, source="etl",
        import_job_id=job_id, before=before, after=after,
    )  # fmt: skip


def upsert_tasks(db, rows, job_id, report, actor: AppUser | None = None) -> None:
    ids = [r.values["task_id"] for r in rows]
    pending = open_changes(db, ids)
    kept = kept_values(db, ids)  # konflik yang dipertahankan System Analyst (DIG-242)
    caught_up: list[int] = []
    for row in rows:
        task_id = row.values["task_id"]
        incoming = typed(row.values, TASK_COLUMNS)
        task = db.get(Task, task_id)
        if task is None:
            db.add(Task(task_id=task_id, **incoming))
            _audit(db, "insert", "tasks", task_id, job_id, after=incoming)
            report.inserted["tasks"] += 1
            continue
        # Impor tidak punya sumber DoD, jadi nilai dari aplikasi dipertahankan. Pengecualiannya
        # bila impor membuka lagi task: DoD terpenuhi tidak sah pada task yang belum selesai.
        if task.dod_fulfilled and incoming["status"] != "done":
            incoming["dod_fulfilled"] = False
        else:
            incoming.pop("dod_fulfilled")
        incoming.pop("project_id")  # ETL tidak memindahkan task; beda proyek ditolak DQ-TSK-014
        current = {c: getattr(task, c) for c in incoming}
        merge = merge_task_import(
            current, incoming, pending.get(task_id, {}), kept.get(task_id, {})
        )
        caught_up.extend(merge.caught_up)
        for conflict in merge.conflicts:
            report.conflicts.append(
                {"task_id": task_id, "field": conflict.field, "current": conflict.current,
                 "incoming": conflict.incoming, "held_with": conflict.held_with}
            )  # fmt: skip
        if not merge.updates:
            report.unchanged["tasks"] += 1
            continue
        before = {c: current[c] for c in merge.updates}
        for column, value in merge.updates.items():
            setattr(task, column, value)
        _audit(db, "update", "tasks", task_id, job_id, before=before, after=merge.updates)
        report.updated["tasks"] += 1
    if caught_up:
        settle(db, caught_up, "caught_up")


def _upsert_simple(db, model, key_column, columns, entity, rows, job_id, report) -> None:
    db.flush()
    # Baris dengan ID sama (misalnya baris Project Plan ganda) cukup dimuat sekali.
    unique = list({row.values[key_column]: row for row in rows}.values())
    for row in unique:
        key = row.values[key_column]
        incoming = typed(row.values, columns)
        existing = db.get(model, key)
        if existing is None:
            db.add(model(**{key_column: key}, **incoming))
            _audit(db, "insert", entity, key, job_id, after=incoming)
            report.inserted[entity] += 1
            continue
        before = {c: getattr(existing, c) for c in columns}
        changed = {c: v for c, v in incoming.items() if before[c] != v}
        if not changed:
            report.unchanged[entity] += 1
            continue
        for column, value in changed.items():
            setattr(existing, column, value)
        _audit(db, "update", entity, key, job_id, before={c: before[c] for c in changed},
               after=changed)  # fmt: skip
        report.updated[entity] += 1


def _made_by_etl(entity: str):
    return select(AuditLog.entity_id).where(
        AuditLog.entity == entity, AuditLog.action == "insert", AuditLog.source == "etl"
    )


def delete_stale_dependencies(db, candidates: Candidates, project_id, job_id, report) -> None:
    """Hapus dependensi buatan ETL yang tidak ada lagi di batch terbaru (review PR #61, 9 Des).

    Tanpa ini, dependensi yang dibalik di Project Plan meninggalkan dua arah di D-06 dan jalur
    kritis tidak bisa dihitung. Hanya untuk task yang barisnya ada di batch; pasangan yang masih
    tertulis di Project Plan tetap dipertahankan walaupun barisnya ditolak validator. Dependensi
    yang tidak dibuat ETL (audit_log) tidak disentuh.
    """
    planned = {row.values["task_id"] for row in candidates.tables["tasks"]}
    pairs = {
        (row.values["task_id"], row.values["depends_on_task_id"])
        for row in candidates.tables["task_dependencies"]
    }
    stale = db.scalars(
        select(TaskDependency)
        .join(Task, Task.task_id == TaskDependency.task_id)
        .where(
            Task.project_id == project_id,
            TaskDependency.task_id.in_(planned),
            TaskDependency.dependency_id.in_(_made_by_etl("task_dependencies")),
        )
        .order_by(TaskDependency.dependency_id)
    ).all()
    for dep in stale:
        if (dep.task_id, dep.depends_on_task_id) in pairs:
            continue
        before = {c: getattr(dep, c) for c in DEP_COLUMNS}
        _audit(db, "delete", "task_dependencies", dep.dependency_id, job_id, before=before)
        db.delete(dep)
        report.deleted["task_dependencies"] += 1
    db.flush()


def keep_app_assignments(db, rows: list[SourceRow], report) -> tuple[list[SourceRow], set[str]]:
    """(baris yang boleh dimuat, task yang sudah dialihkan dari aplikasi) (review PR #61, 9 Des).

    - `released_date` yang diisi di luar ETL tidak ditimpa. Penutupan oleh ETL dikenali dari nilai
      `released_date` terakhir yang ditulis ETL di audit_log: sama dengan nilai sekarang berarti
      ETL yang menutup, jadi ETL boleh membukanya lagi.
    - Task yang punya pengalihan dari aplikasi (`is_takeover`, tidak dibuat ETL) tidak diberi
      assignment baru dan assignment lamanya tidak dibuka lagi, termasuk yang ditutup ETL, karena
      PIC di Project Plan bisa masih orang lama. Barisnya dilaporkan sebagai konflik. Pergantian
      berikutnya pada task itu dicatat lewat aplikasi.
    """
    db.flush()
    task_ids = {row.values["task_id"] for row in rows}
    existing = {
        a.assignment_id: a
        for a in db.scalars(select(Assignment).where(Assignment.task_id.in_(task_ids)))
    }
    made_by_etl = set(db.scalars(_made_by_etl("assignments")))
    handed_over = {
        a.task_id for a in existing.values() if a.is_takeover and a.assignment_id not in made_by_etl
    }
    last_release: dict[str, str | None] = {}
    for entry in db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity == "assignments",
            AuditLog.source == "etl",
            AuditLog.entity_id.in_(existing),
        )
        .order_by(AuditLog.audit_id)
    ):
        if entry.after and "released_date" in entry.after:
            last_release[entry.entity_id] = entry.after["released_date"]

    kept = []
    for row in rows:
        values = dict(row.values)
        current = existing.get(values["assignment_id"])
        conflict = None
        if current is None:
            if values["task_id"] in handed_over:
                incoming = f"{values['resource_id']} mulai {values['assigned_date']}"
                report.conflicts.append(
                    {"task_id": values["task_id"], "field": "assignments",
                     "current": "dialihkan dari aplikasi", "incoming": incoming}
                )  # fmt: skip
                continue
        else:
            released = current.released_date.isoformat() if current.released_date else ""
            closed_by_etl = last_release.get(current.assignment_id) == released
            if released and (values["task_id"] in handed_over or not closed_by_etl):
                conflict = (released, values["released_date"])
                values["released_date"] = released
            if current.is_takeover and current.assignment_id not in made_by_etl:
                values["is_takeover"] = "true"
        if conflict and conflict[0] != conflict[1]:
            report.conflicts.append(
                {"task_id": values["task_id"], "field": "released_date",
                 "current": conflict[0], "incoming": conflict[1] or None}
            )  # fmt: skip
        kept.append(SourceRow(row.number, row.key, values))
    return kept, handed_over


def release_stale_assignments(db, current: list[SourceRow], job_id, report) -> None:
    """Tutup assignment buatan ETL yang tidak lagi diturunkan (review PR #61).

    Assignment dikenali lewat (task, anggota, assigned_date). Bila tanggal itu berubah, misalnya
    PIC yang tadinya bertanggal planned_start kini actual_start, atau task mulai punya riwayat
    anggota di Trello, ETL membuat assignment baru. Yang lama ditutup sehari sebelum assignment
    pengganti paling awal (paling cepat di assigned_date-nya sendiri) supaya beban tidak
    terhitung dua kali di RLI. Hanya assignment yang dibuat ETL (audit_log sumber `etl`) dan masih
    terbuka; penugasan dari form atau pengalihan tidak disentuh. Task yang tidak punya assignment
    lolos validasi di jalan ini juga tidak disentuh, agar penugasan lama tidak hilang hanya karena
    baris penggantinya ditolak. Baris tidak dihapus.

    Batasan: bila satu task punya beberapa anggota dan hanya baris pengganti salah satunya yang
    ditolak validator, assignment lama anggota itu tetap ditutup karena task-nya masih punya
    assignment lain yang lolos. Penolakannya tampil di laporan kualitas; assignment terbentuk lagi
    setelah barisnya diperbaiki dan ETL dijalankan ulang.
    """
    db.flush()
    starts: dict[str, date] = {}
    for row in current:
        task_id, start = row.values["task_id"], date.fromisoformat(row.values["assigned_date"])
        starts[task_id] = min(starts.get(task_id, start), start)
    stale = db.scalars(
        select(Assignment).where(
            Assignment.task_id.in_(starts),
            Assignment.released_date.is_(None),
            Assignment.assignment_id.not_in([row.values["assignment_id"] for row in current]),
            Assignment.assignment_id.in_(_made_by_etl("assignments")),
        )
    )
    for assignment in stale:
        released = max(assignment.assigned_date, starts[assignment.task_id] - timedelta(days=1))
        assignment.released_date = released
        _audit(db, "update", "assignments", assignment.assignment_id, job_id,
               before={"released_date": None}, after={"released_date": released})  # fmt: skip
        report.released["assignments"] += 1


def run_project(db: Session, project_id: str) -> EtlReport:
    """Jalankan ETL satu proyek dari batch Project Plan sukses terakhirnya. Tidak commit."""
    job_id = latest_plan_job(db, project_id)
    report = EtlReport(project_id, job_id)
    if job_id is None:
        return report
    plan = read_plan(db, job_id)
    report.plan_rows = len(plan)
    candidates = assign_ids(db, build(db, plan))
    report.problems = [asdict(p) for p in candidates.problems]
    rejected, orphaned, quality = validate(db, candidates, report)
    # Hasil validasi tampil di laporan kualitas (DIG-146) untuk job batch ini.
    save_report(db, job_id, quality)

    accepted: dict[str, list[SourceRow]] = {}
    for table in LOADED:
        keep = [r for r in candidates.tables[table] if id(r) not in rejected]
        report.rejected[table] = len(candidates.tables[table]) - len(keep)
        accepted[table] = keep

    upsert_tasks(db, accepted["tasks"], job_id, report)
    db.flush()
    # Hanya task proyek ini: dependensi dan assignment yang menunjuk task proyek lain (termasuk
    # baris yang ditolak DQ-TSK-014) dilewati, bukan ditempelkan ke task milik proyek lain.
    present = set(db.scalars(select(Task.task_id).where(Task.project_id == project_id)))
    deps = [
        r for r in accepted["task_dependencies"]
        if r.values["task_id"] in present and r.values["depends_on_task_id"] in present
    ]  # fmt: skip
    asgs = [
        r for r in accepted["assignments"]
        if r.values["task_id"] in present and id(r) not in orphaned
    ]  # fmt: skip
    report.skipped_parent["task_dependencies"] = len(accepted["task_dependencies"]) - len(deps)
    report.skipped_parent["assignments"] = len(accepted["assignments"]) - len(asgs)
    delete_stale_dependencies(db, candidates, project_id, job_id, report)
    asgs, handed_over = keep_app_assignments(db, asgs, report)
    _upsert_simple(db, TaskDependency, "dependency_id", DEP_COLUMNS, "task_dependencies", deps,
                   job_id, report)  # fmt: skip
    _upsert_simple(db, Assignment, "assignment_id", ASG_COLUMNS, "assignments", asgs, job_id,
                   report)  # fmt: skip
    release_stale_assignments(
        db, [r for r in asgs if r.values["task_id"] not in handed_over], job_id, report
    )

    job = db.get(ImportJob, job_id)
    job.details = {**(job.details or {}), "etl": report.as_dict()}
    db.flush()
    return report


def run(db: Session, project_id: str | None = None, as_of: date | None = None) -> list[EtlReport]:
    """ETL semua proyek, atau satu proyek, lalu isi ulang snapshot RLI (DIG-194). Tidak commit.

    Snapshot dihitung di transaksi yang sama bila ada batch yang dimuat, jadi view
    `resource_load_index` untuk tWinner selalu sesuai dengan tasks dan assignments yang baru
    dimuat (DATA_CONTRACT bagian 3).

    Dua jalan bersamaan bisa memberi `next_id` DEP/ASG yang sama dan salah satunya gagal 500
    (review PR #61), jadi jalan berikutnya menunggu sampai transaksi yang sedang berjalan selesai.
    """
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext("etl.load.run"))))
    projects = [project_id] if project_id else plan_projects(db)
    reports = [run_project(db, p) for p in projects]
    if any(r.job_id is not None for r in reports):
        db.flush()
        rli_snapshot.refresh(db, as_of or date.today())
    return reports


__all__ = ["EtlReport", "Problem", "run", "run_project"]
