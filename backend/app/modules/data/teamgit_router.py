"""Unggah riwayat commit (`git log`) ke staging_commit (story DIG-27).

`dry_run=true` (bawaan) hanya membaca dan memeriksa, tanpa import_job dan tanpa menulis staging.
`dry_run=false` menjalankan job `teamgit` lewat runner pipeline (DIG-127). Unggah ulang aman:
commit yang sudah ada dilewati.

Router ini dipasang di router modul Data, sehingga path-nya ikut berawalan /data. Alamat surel
penulis selalu dikirim tersamar (DIG-95).
"""

import hashlib
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.privacy import mask_email, mask_emails_in_text
from app.db.session import get_db
from app.integrations.teamgit.parser import (
    GitLogResult,
    ParsedCommit,
    StructureError,
    parse_git_log,
)
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import AppUser
from app.modules.auth.permissions import Perm

# Diimpor sebagai objek modul karena router.py mengimpor modul ini ketika ia belum selesai dimuat.
from app.modules.data import router as data_routes
from app.modules.data.enums import PROJECT_ID_PATTERN
from app.modules.data.quality.commits import upload_rows, validate_commits
from app.modules.data.quality.store import save_report
from app.modules.data.service import DataValidationError, FieldError
from app.modules.data.teamgit_staging import save_commits
from app.pipeline.config import get_pipeline_settings
from app.pipeline.jobs import JobOutcome, PermanentJobError
from app.pipeline.runner import JobAlreadyRunning, run_job

router = APIRouter()

Db = Annotated[Session, Depends(get_db)]
Importer = Annotated[AppUser, Depends(require_permission(Perm.IMPORT_RUN))]

MAX_BYTES = 10 * 1024 * 1024
PREVIEW_ROWS = 20
EXTENSIONS = (".log", ".txt")
FILE_PROJECT_ID = re.compile(r"PRJ-[0-9]{3,}")


class CommitPreview(BaseModel):
    row: int = Field(description="Nomor baris awal commit di berkas")
    commit_hash: str
    committed_at: datetime
    author: str = Field(description="Email penulis tersamar")
    subject: str
    branch: str | None
    task_code: str | None
    task_code_source: str | None


class CommitAuthor(BaseModel):
    email: str = Field(description="Tersamar")
    name: str
    commits: int


class CommitRuleResult(BaseModel):
    rule_id: str
    level: str
    text: str
    violated: int


class TeamGitImportResult(BaseModel):
    dry_run: bool
    applied: bool = Field(description="true bila job impor berhasil dijalankan")
    file_name: str
    file_sha256: str
    repository: str
    project_id: str | None
    total_blocks: int = Field(description="Semua blok commit di berkas")
    valid_commits: int
    rejected_blocks: int
    duplicate_blocks: int
    first_commit_at: datetime | None
    last_commit_at: datetime | None
    with_task_code: int
    without_task_code: int
    authors: list[CommitAuthor]
    rules: list[CommitRuleResult] = Field(description="Aturan DQ-GIT yang dilanggar")
    preview: list[CommitPreview] = Field(description=f"Paling banyak {PREVIEW_ROWS} commit")
    job_id: int | None = None
    rows_read: int | None = None
    rows_written: int | None = Field(default=None, description="Commit baru")
    already_present: int | None = None


def _invalid(field: str, message: str, error_type: str) -> HTTPException:
    return data_routes.to_http(DataValidationError([FieldError(field, message, error_type)]))


def _project_id(given: str | None, file_name: str) -> str | None:
    """Parameter, atau PRJ-xxx dari nama berkas. Boleh kosong: repositori tanpa proyek."""
    if given:
        if not re.fullmatch(PROJECT_ID_PATTERN, given):
            raise _invalid("project_id", "Gunakan format PRJ-xxx", "project_id_format")
        return given
    found = FILE_PROJECT_ID.search(Path(file_name).stem)
    return found.group() if found else None


def _authors(commits: list[ParsedCommit]) -> list[CommitAuthor]:
    groups: dict[str, list[ParsedCommit]] = defaultdict(list)
    for commit in commits:
        groups[commit.author_email.lower()].append(commit)
    items = [
        CommitAuthor(
            email=mask_email(email),
            name=mask_emails_in_text(found[0].author_name),
            commits=len(found),
        )
        for email, found in groups.items()
    ]
    return sorted(items, key=lambda a: (-a.commits, a.email, a.name))


def _preview(commit: ParsedCommit) -> CommitPreview:
    return CommitPreview(
        row=commit.line,
        commit_hash=commit.commit_hash,
        committed_at=commit.committed_at,
        author=mask_email(commit.author_email),
        subject=mask_emails_in_text(commit.subject),
        branch=mask_emails_in_text(commit.branch) if commit.branch else None,
        task_code=commit.task_code,
        task_code_source=commit.task_code_source,
    )


@router.post(
    "/imports/teamgit",
    response_model=TeamGitImportResult,
    responses={
        status.HTTP_409_CONFLICT: {"description": "Impor TeamGit lain masih berjalan"},
        status.HTTP_413_CONTENT_TOO_LARGE: {"description": "Berkas lebih dari 10 MB"},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Parameter atau berkas tidak sah, atau impor gagal (memuat job_id)"
        },
    },
    summary="Unggah keluaran git log ke staging (pratinjau dulu dengan dry_run)",
)
def import_teamgit(
    db: Db,
    user: Importer,
    file: Annotated[UploadFile, File(description="Keluaran git log --date=iso-strict")],
    repository: Annotated[
        str | None,
        Form(max_length=200, description="Kosong = nama berkas tanpa ekstensi"),
    ] = None,
    project_id: Annotated[
        str | None, Form(description="PRJ-xxx; kosong = diambil dari nama berkas bila ada")
    ] = None,
    dry_run: Annotated[bool, Form(description="true hanya pratinjau, tanpa menyimpan")] = True,
) -> TeamGitImportResult:
    file_name = Path(file.filename or "").name
    if Path(file_name).suffix.lower() not in EXTENSIONS:
        raise _invalid("file", "Berkas harus .log atau .txt", "file_type")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Berkas lebih dari 10 MB")
    repo = (repository or "").strip() or Path(file_name).stem
    project = _project_id(project_id, file_name)
    try:
        result: GitLogResult = parse_git_log(data)
    except StructureError as exc:
        raise _invalid("file", str(exc), "structure") from exc

    commits = result.commits
    quality = validate_commits(db, upload_rows(result, project))
    moments = [c.committed_at for c in commits]
    with_code = sum(c.task_code is not None for c in commits)
    response = TeamGitImportResult(
        dry_run=dry_run,
        applied=False,
        file_name=file_name,
        file_sha256=hashlib.sha256(data).hexdigest(),
        repository=repo,
        project_id=project,
        total_blocks=result.total_blocks,
        valid_commits=len(commits),
        rejected_blocks=len(result.broken),
        duplicate_blocks=len(result.duplicates),
        first_commit_at=min(moments, default=None),
        last_commit_at=max(moments, default=None),
        with_task_code=with_code,
        without_task_code=len(commits) - with_code,
        authors=_authors(commits),
        rules=[
            CommitRuleResult(rule_id=s.rule_id, level=s.level, text=s.text, violated=s.violated)
            for s in quality.summaries
            if s.violated
        ],
        preview=[_preview(c) for c in commits[:PREVIEW_ROWS]],
    )
    if dry_run:
        return response

    def job_fn(work: Session, settings, job_id: int) -> JobOutcome:
        if not commits:
            raise PermanentJobError("Tidak ada commit yang bisa dibaca di berkas ini")
        try:
            written = save_commits(work, result, job_id, repo, project)
            save_report(work, job_id, quality)
            work.commit()
        except SQLAlchemyError as exc:
            # Pesan basis data mengutip isi baris. Disamarkan di sini karena runner menyimpannya
            # ke import_job.error dan log, yang dibaca lewat GET /data/import-jobs.
            message = mask_emails_in_text(str(getattr(exc, "orig", None) or exc))
            raise PermanentJobError(message) from None
        return JobOutcome(
            rows_read=result.total_blocks,
            rows_written=written,
            details={
                "file_name": file_name,
                "file_sha256": response.file_sha256,
                "repository": repo,
                "project_id": project,
                "already_present": len(commits) - written,
                "rejected": len(result.broken),
                "duplicates": len(result.duplicates),
                "with_task_code": with_code,
            },
        )

    # Satu percobaan dan tanpa webhook, sama dengan Project Plan: pengunggah melihat hasilnya.
    settings = get_pipeline_settings().model_copy(update={"import_max_attempts": 1})
    try:
        job = run_job(
            "teamgit",
            sessionmaker(bind=db.get_bind(), autoflush=False, expire_on_commit=False),
            settings,
            trigger="manual",
            triggered_by=user.username,
            job_fn=job_fn,
            notifier=lambda settings, message: False,
        )
    except JobAlreadyRunning as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={"msg": f"Impor TeamGit lain masih berjalan (job {exc.job_id})"},
        ) from exc
    if job.status != "succeeded":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "msg": "Impor TeamGit gagal",
                "job_id": job.job_id,
                "error": job.error,
            },
        )
    return response.model_copy(
        update={
            "applied": True,
            "job_id": job.job_id,
            "rows_read": job.rows_read,
            "rows_written": job.rows_written,
            "already_present": len(commits) - (job.rows_written or 0),
        }
    )
