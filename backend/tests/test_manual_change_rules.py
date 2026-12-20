"""DIG-162: aturan impor terhadap perubahan manual, tanpa basis data."""

from datetime import date, datetime

from app.modules.data.enums import TaskStatus
from app.modules.data.manual_change import KeptValue, OpenChange, merge_task_import, to_text


def change(field, new_value, ids=(1,)):
    return OpenChange(field, new_value, ids, datetime(2026, 11, 16, 9, 0), 7, "status_update")


def test_to_text_normalizes_types():
    assert to_text(None) is None
    assert to_text(True) == "true"
    assert to_text(False) == "false"
    assert to_text(TaskStatus.IN_QA) == "in_qa"
    assert to_text(date(2026, 3, 6)) == "2026-03-06"
    assert to_text(3) == "3"


def test_fields_without_manual_change_are_overwritten():
    result = merge_task_import(
        {"status": "in_progress", "priority_rank": 2},
        {"status": "done", "priority_rank": 2},
        {},
    )
    assert result.updates == {"status": "done"}  # yang sama tidak perlu ditulis ulang
    assert (result.conflicts, result.caught_up) == ([], [])


def test_manual_change_is_not_overwritten_and_reported():
    pending = {"status": change("status", "on_hold")}
    result = merge_task_import({"status": "on_hold"}, {"status": "in_progress"}, pending)
    assert result.updates == {}
    [conflict] = result.conflicts
    assert (conflict.field, conflict.current, conflict.incoming) == (
        "status",
        "on_hold",
        "in_progress",
    )
    assert conflict.change.changed_by == 7


def test_source_that_caught_up_closes_the_change():
    pending = {"priority_rank": change("priority_rank", "5", ids=(3, 4))}
    result = merge_task_import({"priority_rank": 5}, {"priority_rank": 5}, pending)
    assert (result.updates, result.conflicts) == ({}, [])
    assert result.caught_up == [3, 4]


def test_mixed_fields_and_types():
    pending = {"status": change("status", "blocked")}
    result = merge_task_import(
        {"status": TaskStatus.BLOCKED, "actual_finish": None, "priority_rank": 2},
        {"status": "done", "actual_finish": date(2026, 3, 9), "priority_rank": 1},
        pending,
    )
    # actual_finish tidak boleh masuk selagi status blocked dipertahankan: task belum selesai
    # tidak boleh punya tanggal selesai. Kolom di luar kelompok status tetap ditimpa.
    assert result.updates == {"priority_rank": 1}
    assert [(c.field, c.held_with) for c in result.conflicts] == [
        ("status", None),
        ("actual_finish", "status"),
    ]


def test_manual_start_holds_imported_finish_and_status():
    """Mulai manual 10 Nov + selesai impor 4 Nov melanggar ck_tasks_actual_finish_after_start."""
    pending = {"actual_start": change("actual_start", "2026-11-10")}
    result = merge_task_import(
        {"status": "in_progress", "actual_start": date(2026, 11, 10), "actual_finish": None},
        {"status": "done", "actual_start": date(2026, 11, 2), "actual_finish": date(2026, 11, 4)},
        pending,
    )
    assert result.updates == {}
    held = [(c.field, c.held_with, c.change.field) for c in result.conflicts]
    assert held == [
        ("actual_start", None, "actual_start"),
        ("status", "actual_start", "actual_start"),
        ("actual_finish", "actual_start", "actual_start"),
    ]


def test_caught_up_status_does_not_hold_the_group():
    pending = {"status": change("status", "done", ids=(5,))}
    result = merge_task_import(
        {"status": "done", "actual_finish": date(2026, 11, 4)},
        {"status": "done", "actual_finish": date(2026, 11, 5)},
        pending,
    )
    assert (result.updates, result.conflicts, result.caught_up) == (
        {"actual_finish": date(2026, 11, 5)},
        [],
        [5],
    )


def test_conflict_outside_the_group_does_not_hold_status():
    pending = {"priority_rank": change("priority_rank", "1")}
    result = merge_task_import(
        {"priority_rank": 1, "status": "in_progress"},
        {"priority_rank": 3, "status": "in_qa"},
        pending,
    )
    assert result.updates == {"status": "in_qa"}
    assert [c.field for c in result.conflicts] == ["priority_rank"]


def test_columns_only_in_incoming_are_passed_through():
    result = merge_task_import({}, {"task_name": "Form cuti"}, {})
    assert result.updates == {"task_name": "Form cuti"}


# --- DIG-242: penanda konflik yang dipertahankan (kept) ---------------------------------------


def test_kept_value_holds_the_same_incoming_value():
    kept = {"priority_rank": KeptValue("2", "5")}
    result = merge_task_import({"priority_rank": 2}, {"priority_rank": 5}, {}, kept)
    assert (result.updates, result.conflicts, result.kept) == ({}, [], ["priority_rank"])


def test_kept_value_gives_way_to_a_new_incoming_value():
    kept = {"priority_rank": KeptValue("2", "5")}
    result = merge_task_import({"priority_rank": 2}, {"priority_rank": 4}, {}, kept)
    assert (result.updates, result.kept) == ({"priority_rank": 4}, [])


def test_kept_value_is_ignored_once_the_task_value_changed():
    """Nilai task bukan lagi nilai yang dipertahankan, jadi keputusannya sudah tidak berlaku."""
    kept = {"priority_rank": KeptValue("2", "5")}
    result = merge_task_import({"priority_rank": 3}, {"priority_rank": 5}, {}, kept)
    assert result.updates == {"priority_rank": 5}


def test_status_group_is_taken_whole_when_the_import_moves_one_column():
    kept = {
        "status": KeptValue("done", "in_progress"),
        "actual_finish": KeptValue("2026-11-04", None),
    }
    current = {
        "status": "done",
        "actual_start": date(2026, 11, 2),
        "actual_finish": date(2026, 11, 4),
    }
    same = {"status": "in_progress", "actual_start": date(2026, 11, 2), "actual_finish": None}
    held = merge_task_import(current, same, {}, kept)
    assert (held.updates, sorted(held.kept)) == ({}, ["actual_finish", "status"])

    moved = merge_task_import(current, same | {"actual_start": date(2026, 11, 3)}, {}, kept)
    assert moved.updates == {
        "status": "in_progress",
        "actual_start": date(2026, 11, 3),
        "actual_finish": None,
    }
    assert moved.kept == []


def test_kept_columns_join_a_new_status_group_conflict():
    """Konflik baru di kelompok status ikut membawa kolom berpenanda kept (review #90)."""
    kept = {
        "status": KeptValue("done", "in_progress"),
        "dod_fulfilled": KeptValue("true", "false"),
    }
    current = {"status": "done", "actual_finish": date(2026, 11, 5), "dod_fulfilled": True}
    incoming = {"status": "in_progress", "actual_finish": None, "dod_fulfilled": False}
    pending = {"actual_finish": change("actual_finish", "2026-11-05")}
    result = merge_task_import(current, incoming, pending, kept)
    assert result.updates == {} and result.kept == []
    assert {c.field: c.held_with for c in result.conflicts} == {
        "actual_finish": None,
        "status": "actual_finish",
        "dod_fulfilled": "actual_finish",
    }
