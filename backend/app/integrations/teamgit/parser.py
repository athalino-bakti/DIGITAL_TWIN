"""Parser keluaran `git log` (DIG-122) dan pengait kode task (DIG-123). Tanpa basis data.

Format yang dibaca adalah `git log --date=iso-strict`, dengan atau tanpa `--source`. Perintah
ekspor ada di docs/IMPORT_PIPELINE.md.

Blok yang rusak tidak membatalkan berkas: blok itu dilaporkan di `broken` dengan nomor baris
awalnya, dan commit lain tetap dibaca. Berkas tanpa satu pun blok commit memicu `StructureError`.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

MAX_COMMITS = 50_000
TASK_CODE = re.compile(r"(?<![A-Za-z0-9])(TSK-[0-9]{4,16})(?![A-Za-z0-9])", re.IGNORECASE)
_BLOCK = re.compile(r"^commit (\S+)(?:\t(\S+))?(?: \(.*\))?\s*$")
_HASH = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_HEADER = re.compile(r"^([A-Za-z]+):\s*(.*)$")
_AUTHOR = re.compile(r"^(.*?)\s*<([^<>]*)>$")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class StructureError(ValueError):
    """Berkas bukan keluaran `git log` atau melewati batas."""


@dataclass(frozen=True)
class ParsedCommit:
    line: int  # nomor baris `commit <hash>` di berkas, mulai 1
    commit_hash: str
    author_name: str
    author_email: str
    committed_at: datetime
    subject: str
    message: str
    branch: str | None
    is_merge: bool
    task_code: str | None
    task_code_source: str | None  # "message" atau "branch"
    raw: dict[str, Any]


@dataclass(frozen=True)
class BrokenBlock:
    """Blok yang tidak bisa dibaca. `problem`: incomplete, hash, date, atau email."""

    line: int
    commit_hash: str
    problem: str
    column: str
    value: str | None
    message: str


@dataclass
class GitLogResult:
    commits: list[ParsedCommit] = field(default_factory=list)
    broken: list[BrokenBlock] = field(default_factory=list)
    duplicates: list[ParsedCommit] = field(default_factory=list)

    @property
    def total_blocks(self) -> int:
        return len(self.commits) + len(self.broken) + len(self.duplicates)


def find_task_codes(text: str | None) -> list[str]:
    """Kode task unik menurut urutan muncul, huruf besar (pola D-05)."""
    return list(dict.fromkeys(code.upper() for code in TASK_CODE.findall(text or "")))


def link_task(message: str, branch: str | None) -> tuple[str | None, str | None, list[str]]:
    """(kode task, asal kode, semua kode di pesan). Pesan didahulukan daripada nama branch.

    Subject adalah baris pertama pesan, jadi kode di subject otomatis menang atas badan pesan.
    """
    codes = find_task_codes(message)
    if codes:
        return codes[0], "message", codes
    from_branch = find_task_codes(branch)
    return (from_branch[0], "branch", []) if from_branch else (None, None, [])


def decode(data: bytes) -> str:
    """UTF-8 (dengan atau tanpa BOM), atau UTF-16 hasil `>` di Windows PowerShell 5.1."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16", errors="replace")
    else:
        text = data.decode("utf-8-sig", errors="replace")
    return text.replace("\x00", "")  # PostgreSQL menolak NUL di teks dan JSONB


def _branch(ref: str | None) -> str | None:
    if not ref:
        return None
    for prefix in ("refs/heads/", "refs/remotes/", "refs/tags/"):
        if ref.startswith(prefix):
            return ref.removeprefix(prefix)
    return ref


def _parse_block(
    line: int, given_hash: str, ref: str | None, body: list[str]
) -> ParsedCommit | BrokenBlock:
    commit_hash = given_hash.lower()

    def broken(problem: str, column: str, value: str | None, message: str) -> BrokenBlock:
        return BrokenBlock(line, commit_hash, problem, column, value, message)

    headers: dict[str, str] = {}
    start = len(body)
    for index, text in enumerate(body):
        if not text.strip():
            start = index + 1
            break
        if match := _HEADER.match(text):
            headers.setdefault(match.group(1), match.group(2).strip())

    lines: list[str] = []
    for text in body[start:]:
        if text.startswith("    "):
            lines.append(text[4:].rstrip())
        elif not text.strip():
            lines.append("")
        else:
            break  # bagian lain, misalnya `Notes:` atau ringkasan `--stat`
    message = "\n".join(lines).strip("\n")

    if not _HASH.fullmatch(commit_hash):
        return broken("hash", "commit_hash", given_hash, "Hash bukan 40 atau 64 heksadesimal")
    author = _AUTHOR.match(headers.get("Author", ""))
    when = headers.get("AuthorDate") or headers.get("Date")
    if author is None:
        return broken("incomplete", "author", None, "Baris Author tidak ada atau tidak lengkap")
    if not when:
        return broken("incomplete", "committed_at", None, "Baris Date tidak ada")
    if not message.strip():
        return broken("incomplete", "message", None, "Pesan commit kosong")
    try:
        committed_at = datetime.fromisoformat(when)
    except ValueError:
        committed_at = None
    if committed_at is None or committed_at.tzinfo is None:
        return broken(
            "date",
            "committed_at",
            when,
            "Tanggal bukan ISO 8601 dengan zona waktu; pakai --date=iso-strict",
        )
    name, email = author.group(1).strip(), author.group(2).strip()
    if not _EMAIL.fullmatch(email):
        return broken("email", "author_email", email, "Email penulis tidak berbentuk email")

    branch = _branch(ref)
    task_code, source, codes = link_task(message, branch)
    raw: dict[str, Any] = {"headers": headers}
    if ref:
        raw["ref"] = ref
    if len(codes) > 1:
        raw["task_codes"] = codes
    return ParsedCommit(
        line=line,
        commit_hash=commit_hash,
        author_name=name,
        author_email=email,
        committed_at=committed_at,
        subject=message.split("\n", 1)[0],
        message=message,
        branch=branch,
        is_merge="Merge" in headers,
        task_code=task_code,
        task_code_source=source,
        raw=raw,
    )


def parse_git_log(data: bytes | str) -> GitLogResult:
    text = data if isinstance(data, str) else decode(data)
    blocks: list[tuple[int, str, str | None, list[str]]] = []
    for number, row in enumerate(re.split(r"\r\n|\n", text), start=1):
        if match := _BLOCK.match(row):
            blocks.append((number, match.group(1), match.group(2), []))
        elif blocks:
            blocks[-1][3].append(row)
    if not blocks:
        raise StructureError(
            "Berkas bukan keluaran git log: tidak ada baris yang diawali 'commit <hash>'"
        )
    if len(blocks) > MAX_COMMITS:
        raise StructureError(f"Berkas memuat lebih dari {MAX_COMMITS} commit")

    result = GitLogResult()
    seen: set[str] = set()
    for block in blocks:
        parsed = _parse_block(*block)
        if isinstance(parsed, BrokenBlock):
            result.broken.append(parsed)
        elif parsed.commit_hash in seen:
            result.duplicates.append(parsed)
        else:
            seen.add(parsed.commit_hash)
            result.commits.append(parsed)
    return result
