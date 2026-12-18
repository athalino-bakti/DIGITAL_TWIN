import { useEffect, useState } from 'react';
import { getComplexityMandays, type ComplexityMandays } from './api';

const number = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 });
const show = (value: number | null) => (value === null ? '–' : `${number.format(value)} hari`);

type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; rows: ComplexityMandays[] };

function Average({ value, row }: { value: number | null; row: ComplexityMandays }) {
  const outside = value !== null && (value < row.min_days || value > row.max_days);
  return <>{show(value)}{outside && <span className="cell-sub text-danger">{value > row.max_days ? 'di atas rentang' : 'di bawah rentang'}</span>}</>;
}

/** Rentang hari master D-04 dibandingkan dengan mandays task (DIG-237). `version` memaksa muat ulang. */
export function MandaysTable({ projectId, version }: { projectId: string; version: number }) {
  const [load, setLoad] = useState<Load>({ state: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    setLoad({ state: 'loading' });
    getComplexityMandays(projectId || undefined, controller.signal)
      .then((rows) => setLoad({ state: 'ready', rows }))
      .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === 'AbortError')) setLoad({ state: 'error' }); });
    return () => controller.abort();
  }, [projectId, version]);

  return (
    <section className="module-panel mandays-panel" aria-labelledby="mandays-title">
      <div className="panel-heading">
        <div>
          <h2 id="mandays-title">Mandays dibanding master data</h2>
          <p className="panel-subtitle">{projectId ? `Task proyek ${projectId}` : 'Task semua proyek'}, tanpa yang dibatalkan. Aktual adalah durasi hari kerja dari mulai sampai selesai, jadi termasuk waktu menunggu.</p>
        </div>
      </div>
      {load.state === 'loading' && <div className="empty-state"><p>Memuat mandays…</p></div>}
      {load.state === 'error' && <div className="empty-state"><h3>Perbandingan mandays belum bisa dimuat</h3><p>Muat ulang halaman untuk mencoba lagi.</p></div>}
      {load.state === 'ready' && (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Level</th>
                <th scope="col" className="num">Rentang master</th>
                <th scope="col" className="num">Bobot beban</th>
                <th scope="col" className="num">Task</th>
                <th scope="col" className="num">Rata-rata estimasi</th>
                <th scope="col" className="num">Estimasi di luar rentang</th>
                <th scope="col" className="num">Rata-rata aktual</th>
              </tr>
            </thead>
            <tbody>
              {load.rows.map((row) => (
                <tr key={row.complexity_id}>
                  <td><strong className="cell-title">{row.complexity_name}</strong><span className="text-data cell-sub">{row.complexity_id}</span></td>
                  <td className="num text-data">{number.format(row.min_days)}–{number.format(row.max_days)} hari</td>
                  <td className="num text-data">{number.format(row.load_weight)}</td>
                  <td className="num text-data">{row.task_count}</td>
                  <td className="num text-data"><Average value={row.estimated_avg} row={row} /></td>
                  <td className="num text-data">{row.below_range + row.above_range}{row.below_range + row.above_range > 0 && <span className="cell-sub">{row.below_range} di bawah, {row.above_range} di atas</span>}</td>
                  <td className="num text-data"><Average value={row.actual_avg} row={row} /><span className="cell-sub">{row.done_count} task selesai</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
