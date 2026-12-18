"""Tabel internal J&C untuk riwayat commit TeamGit (DIG-121), bukan bagian D-01 s.d. D-11.

`staging_commit` menyimpan commit apa adanya, satu baris per (repository, hash). Commit tidak
berubah setelah dibuat, jadi impor ulang dari berkas yang tumpang tindih tidak menambah baris dan
`import_job_id` tetap menunjuk job pertama yang menyimpannya (sama dengan Trello).

- `task_code` tanpa FK ke D-05: commit berkode task yang belum ada tetap disimpan, validator yang
  menandainya (DQ-GIT-006).
- `resource_id` tidak disimpan. Penulis dicocokkan lewat `resource_alias` saat dibaca, sehingga
  alias yang dipetakan belakangan langsung berlaku untuk commit lama.
- `author_email` dan `raw` memuat data pribadi dan tidak pernah dikirim apa adanya lewat API
  (docs/SECURITY_CHECKLIST.md).
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.modules.data.enums import PROJECT_ID_PATTERN, TASK_ID_PATTERN
from app.modules.data.import_job_models import ImportJob
from app.modules.data.models import matches

# SHA-1 (40) atau SHA-256 (64), huruf kecil.
COMMIT_HASH_PATTERN = "^([0-9a-f]{40}|[0-9a-f]{64})$"


class StagingCommit(Base):
    __tablename__ = "staging_commit"
    __table_args__ = (
        CheckConstraint(matches("commit_hash", COMMIT_HASH_PATTERN), name="commit_hash_format"),
        CheckConstraint(matches("project_id", PROJECT_ID_PATTERN), name="project_id_format"),
        CheckConstraint(matches("task_code", TASK_ID_PATTERN), name="task_code_format"),
        CheckConstraint("task_code_source IN ('message', 'branch')", name="task_code_source_valid"),
        CheckConstraint(
            "(task_code IS NULL) = (task_code_source IS NULL)", name="task_code_has_source"
        ),
        Index("ix_staging_commit_task_code", "task_code"),
        Index("ix_staging_commit_project_id_committed_at", "project_id", "committed_at"),
    )

    repository: Mapped[str] = mapped_column(Text, primary_key=True)
    commit_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    # Tanpa FK ke projects: proyek yang belum ada di D-01 tetap masuk.
    project_id: Mapped[str | None] = mapped_column(String(20))
    author_name: Mapped[str] = mapped_column(Text)
    author_email: Mapped[str] = mapped_column(Text)
    committed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    subject: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    branch: Mapped[str | None] = mapped_column(Text)
    is_merge: Mapped[bool] = mapped_column(Boolean, server_default=false())
    task_code: Mapped[str | None] = mapped_column(String(20))
    task_code_source: Mapped[str | None] = mapped_column(String(10))
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    import_job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey(ImportJob.job_id, ondelete="SET NULL")
    )
