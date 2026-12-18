"""DIG-122, DIG-123, DIG-124: parser git log dan pengait kode task, tanpa basis data."""

from datetime import date, datetime

import pytest

from app.integrations.teamgit import parser
from app.integrations.teamgit.parser import StructureError, link_task, parse_git_log
from synthetic.raw_sources import format_git_log, git_commits
from synthetic.world import build_world

HASH = "a" * 40
OTHER = "b" * 40


def block(commit_hash=HASH, message="feat: login [TSK-0012]", ref="", extra="", **header) -> str:
    author = header.get("author", "Sari P <sari@devti.example>")
    when = header.get("date", "2026-11-03T09:00:00+07:00")
    body = "\n".join(f"    {line}" for line in message.split("\n"))
    return (
        f"commit {commit_hash}{ref}\n{extra}Author: {author}\nDate:   {when}\n\n{body}\n"
    )  # fmt: skip


@pytest.fixture(scope="module")
def world():
    return build_world(42, date(2026, 11, 6))


def test_synthetic_logs_round_trip(world):
    total = tagged = 0
    task_ids = {task.task_id for task in world.tasks}
    for entries in git_commits(world).values():
        result = parse_git_log(format_git_log(entries))
        assert not result.broken and not result.duplicates
        assert [
            (c.commit_hash, c.author_name, c.author_email, c.committed_at, c.message)
            for c in result.commits
        ] == [
            (e["hash"], e["author"], e["email"], datetime.fromisoformat(e["date"]), e["message"])
            for e in entries
        ]
        codes = [c.task_code for c in result.commits if c.task_code]
        assert set(codes) <= task_ids
        total, tagged = total + len(entries), tagged + len(codes)
    assert (total, tagged) == (361, 313)  # sisanya 47 tanpa kode dan 1 hotfix [WLI-0058]


@pytest.mark.parametrize(
    "encode",
    [
        lambda t: t.encode(),
        lambda t: t.replace("\n", "\r\n").encode(),
        lambda t: t.encode("utf-8-sig"),
        lambda t: t.replace("\n", "\r\n").encode("utf-16"),  # `>` di Windows PowerShell 5.1
    ],
    ids=["lf", "crlf", "bom", "utf16"],
)
def test_encodings_and_line_endings(encode):
    (commit,) = parse_git_log(encode(block(message="feat: é [TSK-0012]\n\nbadan"))).commits
    assert (commit.subject, commit.message) == ("feat: é [TSK-0012]", "feat: é [TSK-0012]\n\nbadan")


def test_source_ref_merge_and_other_sections():
    text = (
        block(ref="\trefs/heads/feat/tsk-0034-cuti (HEAD -> main)", message="Merge cuti",
              extra=f"Merge: {'c' * 7} {'d' * 7}\n")
        + "\nNotes:\n    catatan TSK-0099\n\n app/main.py | 2 +-\n\n"
        + block(OTHER)
    )  # fmt: skip
    merge, plain = parse_git_log(text).commits
    assert (merge.branch, merge.is_merge, merge.message) == (
        "feat/tsk-0034-cuti",
        True,
        "Merge cuti",
    )
    assert (merge.task_code, merge.task_code_source) == ("TSK-0034", "branch")
    assert (plain.branch, plain.is_merge, plain.task_code_source) == (None, False, "message")


def test_broken_block_only_rejects_itself():
    text = "\n".join(
        [
            block(HASH),
            block("zzz"),
            block("c" * 40, date="Tue Nov 3 09:00:00 2026 +0700"),
            block("d" * 40, date="2026-11-03T09:00:00"),
            block("e" * 40, author="tanpa email"),
            block("f" * 40, author="Sari <bukan-email>"),
            block("1" * 40, message=""),
            block(HASH),
            block(OTHER),
        ]
    )
    result = parse_git_log(text)
    assert [c.commit_hash for c in result.commits] == [HASH, OTHER]
    assert [b.problem for b in result.broken] == [
        "hash", "date", "date", "incomplete", "email", "incomplete",
    ]  # fmt: skip
    assert [c.commit_hash for c in result.duplicates] == [HASH]
    assert result.total_blocks == 9
    assert text.split("\n")[result.broken[0].line - 1] == "commit zzz"


@pytest.mark.parametrize("data", [b"", b"tanggal,pesan\n1,2\n", b"\x00\x01\x02PK"])
def test_file_that_is_not_a_git_log(data):
    with pytest.raises(StructureError):
        parse_git_log(data)


def test_too_many_commits(monkeypatch):
    monkeypatch.setattr(parser, "MAX_COMMITS", 1)
    with pytest.raises(StructureError):
        parse_git_log(block(HASH) + "\n" + block(OTHER))


@pytest.mark.parametrize(
    ("message", "branch", "expected"),
    [
        ("feat: login [TSK-0012]", None, ("TSK-0012", "message")),
        ("TSK-0012: login", None, ("TSK-0012", "message")),
        ("login (tsk-0012)", None, ("TSK-0012", "message")),
        ("login", "feat/tsk-0012-login", ("TSK-0012", "branch")),
        ("login TSK-0013", "feat/TSK-0012-login", ("TSK-0013", "message")),
        ("login\n\nMenutup TSK-0014", "feat/TSK-0012", ("TSK-0014", "message")),
        ("[TSK-0015] login\n\nLihat TSK-0014", None, ("TSK-0015", "message")),
        ("XTSK-0012", None, (None, None)),
        ("TSK-12", None, (None, None)),
        ("TSK-00123x", None, (None, None)),
        ("TSK-" + "1" * 40, None, (None, None)),
        ("hotfix [WLI-0058]", "main", (None, None)),
    ],
)
def test_link_task(message, branch, expected):
    assert link_task(message, branch)[:2] == expected


def test_all_codes_are_kept_in_raw():
    (commit,) = parse_git_log(block(message="[TSK-0015] a\n\nTSK-0014 dan tsk-0015")).commits
    assert commit.raw["task_codes"] == ["TSK-0015", "TSK-0014"]
