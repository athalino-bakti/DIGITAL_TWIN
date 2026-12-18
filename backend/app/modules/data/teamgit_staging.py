"""Simpan hasil parser git log (DIG-122) ke staging_commit (DIG-121).

Fungsi di sini tidak melakukan commit; pemanggil (job impor) yang menentukan batas transaksi.
"""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.integrations.teamgit.parser import GitLogResult
from app.modules.data.commit_models import StagingCommit

CHUNK = 1000


def save_commits(
    db: Session, result: GitLogResult, job_id: int, repository: str, project_id: str | None
) -> int:
    """Tambahkan commit baru; yang sudah ada dilewati. Mengembalikan jumlah baris baru."""
    statement = (
        insert(StagingCommit)
        .on_conflict_do_nothing(index_elements=["repository", "commit_hash"])
        .returning(StagingCommit.commit_hash)
    )
    rows = [
        {
            "repository": repository,
            "commit_hash": commit.commit_hash,
            "project_id": project_id,
            "author_name": commit.author_name,
            "author_email": commit.author_email,
            "committed_at": commit.committed_at,
            "subject": commit.subject,
            "message": commit.message,
            "branch": commit.branch,
            "is_merge": commit.is_merge,
            "task_code": commit.task_code,
            "task_code_source": commit.task_code_source,
            "raw": commit.raw,
            "import_job_id": job_id,
        }
        for commit in result.commits
    ]
    return sum(
        len(db.execute(statement, rows[start : start + CHUNK]).all())
        for start in range(0, len(rows), CHUNK)
    )
