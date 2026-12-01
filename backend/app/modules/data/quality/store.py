"""Simpan hasil validator ke data_quality_result dan rejected_row (DIG-145)."""

from dataclasses import replace

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.modules.data.quality.engine import Report, RuleSummary
from app.modules.data.quality_models import DataQualityResult, RejectedRow


def save_report(db: Session, job_id: int, report: Report) -> tuple[int, int]:
    """Ganti hasil kualitas job `job_id` dari sumber yang dimuat `report`. Tidak commit.

    Hasil sumber lain untuk job yang sama tetap ada, misalnya hasil `quality.run --trello` tidak
    terhapus saat ETL menyimpan hasil `project_plan` (review PR #61).
    Mengembalikan (jumlah aturan, jumlah temuan) yang disimpan.
    """
    # Laporan gabungan (`quality.run`) bersumber "a,b"; sumber tiap baris juga ikut.
    sources = set(report.source.split(","))
    sources |= {s.source for s in report.summaries} | {f.source for f in report.findings}
    db.execute(
        delete(DataQualityResult).where(
            DataQualityResult.job_id == job_id, DataQualityResult.source.in_(sources)
        )
    )
    db.execute(
        delete(RejectedRow).where(RejectedRow.job_id == job_id, RejectedRow.source.in_(sources))
    )
    # merge() bisa memuat aturan yang sama dua kali untuk satu sumber; jumlahkan supaya
    # unik (job_id, source, rule_id) tidak dilanggar.
    summaries: dict[tuple[str, str], RuleSummary] = {}
    for s in report.summaries:
        key = (s.source, s.rule_id)
        if key in summaries:
            first = summaries[key]
            summaries[key] = replace(
                first, checked=first.checked + s.checked, violated=first.violated + s.violated
            )
        else:
            summaries[key] = s
    db.add_all(
        DataQualityResult(
            job_id=job_id,
            source=s.source,
            rule_id=s.rule_id,
            table_name=s.table,
            characteristic=s.characteristic,
            level=s.level,
            rule_text=s.text,
            checked=s.checked,
            violated=s.violated,
        )
        for s in summaries.values()
    )
    db.add_all(
        RejectedRow(
            job_id=job_id,
            source=f.source,
            table_name=f.table,
            row_number=f.row_number,
            row_key=f.row_key,
            rule_id=f.rule_id,
            characteristic=f.characteristic,
            level=f.level,
            column_name=f.column,
            value=f.value,
            message=f.message,
        )
        for f in report.findings
    )
    return len(summaries), len(report.findings)
