"""Aturan staging commit TeamGit (DIG-122, DIG-123).

Hanya blok yang tidak terbaca yang ditolak (001 s.d. 004). Commit tanpa kode task, berkode task
yang tidak dikenal, atau yang penulisnya belum dipetakan tetap disimpan dengan peringatan, karena
commit adalah bukti aktivitas dan bisa dikaitkan setelah task atau alias-nya ada.

Alamat surel di temuan selalu disamarkan sebelum laporan dikembalikan (DIG-95), jadi
`rejected_row`, API laporan kualitas, dan CSV-nya tidak memuat surel utuh.
"""

from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.privacy import mask_email, mask_emails_in_text
from app.integrations.teamgit.parser import GitLogResult
from app.modules.data.commit_models import StagingCommit
from app.modules.data.enums import IdentitySource
from app.modules.data.models import Task
from app.modules.data.quality.engine import (
    PERINGATAN,
    TOLAK,
    Hit,
    Report,
    Rule,
    SourceRow,
    register,
    run_rules,
)
from app.modules.data.resource_alias_models import ResourceAlias

TABLE = "staging_commit"
TASKS = "commit_tasks"  # rujukan D-05: task_id -> project_id
AUTHORS = "commit_authors"  # rujukan alias_key teamgit yang sudah dipetakan


def _problem(kind: str):
    """Temuan yang sudah ditentukan parser, dibawa di kolom `problem`."""

    def check(rows, ctx):
        for row in rows:
            if row.values.get("problem") == kind:
                column = row.values["problem_column"]
                yield Hit(row, column, row.values["problem_value"], row.values["problem_message"])

    return check


def _readable(rows):
    return (row for row in rows if not row.values.get("problem"))


def _unknown_task(rows, ctx):
    for row in _readable(rows):
        code = row.values["task_code"]
        if code and code not in ctx.keys(TASKS):
            yield Hit(row, "task_code", code, f"{code} tidak ada di D-05 tasks")


def _unmapped_author(rows, ctx):
    for row in _readable(rows):
        if row.values["author_email"].strip().lower() not in ctx.keys(AUTHORS):
            yield Hit(
                row,
                "author_email",
                row.values["author_email"],
                "Penulis commit belum dipetakan ke anggota tim (resource_alias)",
            )


def _no_task_code(rows, ctx):
    for row in _readable(rows):
        if not row.values["task_code"]:
            yield Hit(
                row,
                "subject",
                row.values["subject"],
                "Pesan dan branch tidak memuat kode TSK-; commit hanya terkait ke penulis "
                "dan repositori",
            )


def _other_project(rows, ctx):
    owner = {r.key: r.values["project_id"] for r in ctx.tables.get(TASKS, [])}
    for row in _readable(rows):
        project, code = row.values["project_id"], row.values["task_code"]
        if project and owner.get(code, project) != project:
            yield Hit(
                row, "task_code", code, f"{code} milik {owner[code]}, repositori ini {project}"
            )


def _branch_only(rows, ctx):
    for row in _readable(rows):
        if row.values["task_code_source"] == "branch":
            yield Hit(
                row,
                "branch",
                row.values["branch"],
                "Kode task hanya dari nama branch. git log --source bisa menyebut branch fitur "
                "untuk commit lama di main, jadi periksa kaitannya",
            )


GIT_RULES = [
    register(Rule(f"DQ-GIT-{number}", TABLE, characteristic, level, text, check))
    for number, characteristic, level, text, check in (
        ("001", "completeness", TOLAK, "Blok commit memuat Author, Date, dan pesan",
         _problem("incomplete")),
        ("002", "consistency", TOLAK, "Hash commit 40 atau 64 heksadesimal", _problem("hash")),
        ("003", "consistency", TOLAK, "Tanggal commit ISO 8601 dengan zona waktu",
         _problem("date")),
        ("004", "consistency", TOLAK, "Email penulis berbentuk email", _problem("email")),
        ("005", "consistency", PERINGATAN, "Hash commit tidak ganda dalam satu berkas",
         _problem("duplicate")),
        ("006", "consistency", PERINGATAN, "Kode task commit dikenal di D-05", _unknown_task),
        ("007", "traceability", PERINGATAN, "Penulis commit sudah dipetakan ke anggota tim",
         _unmapped_author),
        ("008", "completeness", PERINGATAN, "Commit memuat kode task", _no_task_code),
        ("009", "consistency", PERINGATAN, "Kode task milik proyek repositori yang sama",
         _other_project),
        ("010", "traceability", PERINGATAN, "Kode task berasal dari pesan commit", _branch_only),
    )
]  # fmt: skip


def _row(number, commit, project_id: str | None, **problem: str) -> SourceRow:
    return SourceRow(
        number,
        commit.commit_hash,
        {
            "author_email": commit.author_email,
            "subject": commit.subject,
            "branch": commit.branch or "",
            "task_code": commit.task_code or "",
            "task_code_source": commit.task_code_source or "",
            "project_id": project_id or "",
            **problem,
        },
    )


def upload_rows(result: GitLogResult, project_id: str | None) -> list[SourceRow]:
    """Baris dari satu berkas unggahan, termasuk blok rusak dan hash ganda."""
    rows = [_row(c.line, c, project_id) for c in result.commits]
    rows += [
        _row(
            c.line,
            c,
            project_id,
            problem="duplicate",
            problem_column="commit_hash",
            problem_value=c.commit_hash,
            problem_message="Hash sudah muncul di berkas ini; kemunculan pertama yang dipakai",
        )
        for c in result.duplicates
    ]
    rows += [
        SourceRow(
            b.line,
            b.commit_hash,
            {
                "problem": b.problem,
                "problem_column": b.column,
                "problem_value": b.value or "",
                "problem_message": b.message,
            },
        )
        for b in result.broken
    ]
    return sorted(rows, key=lambda row: row.number or 0)


def staged_rows(db: Session) -> list[SourceRow]:
    """Semua commit yang tersimpan, untuk diperiksa ulang setelah task atau alias berubah."""
    commits = db.scalars(
        select(StagingCommit).order_by(StagingCommit.repository, StagingCommit.commit_hash)
    )
    return [_row(None, commit, commit.project_id) for commit in commits]


def _mask(column: str | None, value: str | None) -> str | None:
    if not value:
        return value
    return mask_email(value) if column == "author_email" else mask_emails_in_text(value)


def validate_commits(db: Session, rows: list[SourceRow], source: str = "teamgit") -> Report:
    tasks = db.execute(select(Task.task_id, Task.project_id)).tuples()
    keys = db.scalars(
        select(ResourceAlias.alias_key).where(ResourceAlias.source == IdentitySource.TEAMGIT)
    )
    tables = {
        TABLE: rows,
        TASKS: [SourceRow(None, task_id, {"project_id": pid}) for task_id, pid in tasks],
        AUTHORS: [SourceRow(None, key, {}) for key in keys],
    }
    report = run_rules(tables, source, GIT_RULES)
    report.findings = [
        replace(f, value=_mask(f.column, f.value), message=mask_emails_in_text(f.message))
        for f in report.findings
    ]
    return report
