import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '../../../shared/api/client';
import { useProjectScope } from '../projectScope';
import { TASK_STATUS_LABEL } from '../tasks/api';
import { listConflicts, resolveConflict, type Resolution, type TaskConflict } from './api';
import { FIELD_LABEL, SOURCE_LABEL, showValue, trigger, units, type ConflictUnit } from './rules';

type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; conflicts: TaskConflict[] };
type Notice = { tone: 'success' | 'danger'; text: string };

const failure = (error: unknown) => error instanceof ApiError ? error.message : 'API belum terhubung. Coba lagi.';
const dateTime = new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' });

/**
 * Tab Konflik impor (DIG-242): kolom task yang diubah dari aplikasi tidak ditimpa impor Project
 * Plan. Di sini Admin Data (atau System Analyst yang memegang peran master data, `master_data:write`)
 * memilih mempertahankan nilai aplikasi atau mengambil nilai impor.
 * Status dan tanggal aktual dikonfirmasi bersama supaya kombinasinya tetap sah.
 */
export function ConflictsPanel() {
  const [projectId] = useProjectScope();
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);

  const refresh = useCallback((signal?: AbortSignal) => {
    listConflicts(projectId, signal)
      .then((conflicts) => setLoad({ state: 'ready', conflicts }))
      .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === 'AbortError')) setLoad({ state: 'error' }); });
  }, [projectId]);

  useEffect(() => {
    const controller = new AbortController();
    setLoad({ state: 'loading' });
    refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  async function resolve(conflict: TaskConflict, unit: ConflictUnit, resolution: Resolution) {
    const id = `${conflict.task_id}:${unit.key}`;
    setBusy(id);
    setNotice(null);
    try {
      await resolveConflict(conflict.task_id, unit.key, resolution);
      const done = resolution === 'kept' ? 'nilai aplikasi dipertahankan' : 'nilai impor diterapkan';
      setNotice({ tone: 'success', text: `${conflict.task_id} · ${unit.label}: ${done}.` });
    } catch (error) {
      setNotice({ tone: 'danger', text: `${conflict.task_id} · ${unit.label}: ${failure(error)}` });
    } finally {
      setBusy(null);
      refresh();
    }
  }

  const conflicts = load.state === 'ready' ? load.conflicts : [];
  return (
    <section className="module-panel" aria-labelledby="conflicts-title">
      <div className="panel-heading">
        <div>
          <h2 id="conflicts-title">Konflik perubahan manual vs impor</h2>
          <p className="panel-subtitle">Kolom task yang sudah diubah dari aplikasi tidak ditimpa impor Project Plan. Pilih nilai mana yang berlaku. Bila nilai aplikasi dipertahankan, impor berikutnya dengan nilai yang sama tidak menimpanya lagi sampai Project Plan berubah.</p>
        </div>
      </div>

      {notice && (
        <p className={`inline-notice ${notice.tone}`} role="status">
          <span>{notice.text}</span>
          <button type="button" className="link-button" onClick={() => setNotice(null)}>Tutup</button>
        </p>
      )}

      {load.state === 'loading' && <div className="empty-state"><p>Memuat konflik…</p></div>}
      {load.state === 'error' && (
        <div className="empty-state">
          <h3>Konflik belum bisa dimuat</h3>
          <p>Pastikan API dan basis data sudah berjalan.</p>
          <button type="button" className="button button-ghost" onClick={() => { setLoad({ state: 'loading' }); refresh(); }}>Coba lagi</button>
        </div>
      )}
      {load.state === 'ready' && conflicts.length === 0 && (
        <div className="empty-state">
          <h3>Tidak ada konflik</h3>
          <p>Semua perubahan dari aplikasi sudah sama dengan impor Project Plan terakhir, atau belum ada impor sesudahnya.</p>
        </div>
      )}

      {conflicts.length > 0 && (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Task</th>
                <th scope="col">Kolom</th>
                <th scope="col">Nilai aplikasi</th>
                <th scope="col">Nilai impor</th>
                <th scope="col">Diubah</th>
                <th scope="col"><span className="visually-hidden">Aksi</span></th>
              </tr>
            </thead>
            <tbody>
              {conflicts.flatMap((conflict) => units(conflict).flatMap((unit) => {
                const cause = trigger(unit);
                const id = `${conflict.task_id}:${unit.key}`;
                const span = unit.fields.length;
                return unit.fields.map((f, i) => (
                  <tr key={`${id}:${f.field}`} className={i > 0 ? 'conflict-row-cont' : undefined}>
                    {i === 0 && (
                      <td rowSpan={span}>
                        <span className="text-data">{conflict.task_id}</span>
                        <span className="cell-sub">{conflict.task_name}</span>
                        <span className="cell-sub">{conflict.project_id} · job impor #{conflict.import_job_id}</span>
                      </td>
                    )}
                    <td>
                      {FIELD_LABEL[f.field] ?? f.field}
                      {f.held_with && <span className="cell-sub">ikut ditahan</span>}
                    </td>
                    <td>{showValue(f.field, f.current, TASK_STATUS_LABEL)}</td>
                    <td>{showValue(f.field, f.incoming, TASK_STATUS_LABEL)}</td>
                    {i === 0 && (
                      <td rowSpan={span}>
                        {SOURCE_LABEL[cause.source] ?? cause.source}
                        <span className="cell-sub">{cause.changed_by ?? 'akun dihapus'}</span>
                        <span className="cell-sub">{dateTime.format(new Date(cause.changed_at))}</span>
                      </td>
                    )}
                    {i === 0 && (
                      <td rowSpan={span}>
                        <div className="row-actions">
                          <button type="button" className="button button-ghost" disabled={busy !== null} onClick={() => resolve(conflict, unit, 'kept')}>Pertahankan</button>
                          <button type="button" className="button" disabled={busy !== null} onClick={() => resolve(conflict, unit, 'import_taken')}>{busy === id ? 'Menyimpan…' : 'Ambil nilai impor'}</button>
                        </div>
                      </td>
                    )}
                  </tr>
                ));
              }))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
