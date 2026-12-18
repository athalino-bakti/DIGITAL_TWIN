import { useEffect, useState } from 'react';
import { ABSENCE_LABEL } from '../../data/availability/api';
import { getHeatmapCellDetail, type HeatmapCellDetail } from './api';
import { capacityFormula, mandaysText, number2, shortDate } from './rules';

type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; data: HeatmapCellDetail };

const itemLabel = (item: HeatmapCellDetail['items'][number]) => (item.item_type === 'operational' ? 'Operasional' : item.is_hotfix ? 'Hotfix' : `Tiket ${item.severity ?? 'tanpa severity'}`);

/** Asal angka satu sel heatmap: bobot task, beban non-proyek, cuti, dan libur (DIG-237). */
export function CellDetail({ resourceId, weekStart }: { resourceId: string; weekStart: string }) {
  const [load, setLoad] = useState<Load>({ state: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    setLoad({ state: 'loading' });
    getHeatmapCellDetail(resourceId, weekStart, controller.signal)
      .then((data) => setLoad({ state: 'ready', data }))
      .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === 'AbortError')) setLoad({ state: 'error' }); });
    return () => controller.abort();
  }, [resourceId, weekStart]);

  if (load.state === 'loading') return <p>Memuat asal angka…</p>;
  if (load.state === 'error') return <p className="text-danger">Asal angka belum bisa dimuat. Pilih ulang sel ini untuk mencoba lagi.</p>;
  const { data } = load;
  return (
    <div className="heatmap-trace">
      <h4>Kapasitas</h4>
      <p>{capacityFormula(data)}</p>
      {(data.absences.length > 0 || data.holidays.length > 0) && (
        <ul>
          {data.absences.map((item) => <li key={item.date_start}>{ABSENCE_LABEL[item.absence_type]} {shortDate(item.date_start)} s.d. {shortDate(item.date_end)}: {item.working_days} hari kerja hilang</li>)}
          {data.holidays.map((item) => <li key={item.holiday_date}>Libur {shortDate(item.holiday_date)}: {item.holiday_name}</li>)}
        </ul>
      )}
      <h4>Beban</h4>
      {data.tasks.length + data.items.length === 0 ? <p>Tidak ada beban aktif di minggu ini.</p> : (
        <div className="table-scroll">
          <table className="data-table">
            <thead><tr><th scope="col">Asal beban</th><th scope="col">Kompleksitas</th><th scope="col" className="num">Bobot</th><th scope="col" className="num">Hari aktif</th><th scope="col" className="num">Beban</th><th scope="col" className="num">Mandays minggu ini</th></tr></thead>
            <tbody>
              {data.tasks.map((task) => (
                <tr key={task.task_id}>
                  <td><span className="cell-title">{task.task_name}</span><span className="cell-sub text-data">{task.task_id} · {task.project_name}</span></td>
                  <td>{task.complexity_name}</td>
                  <td className="num text-data">{number2(task.load_weight)}</td>
                  <td className="num text-data">{task.active_days}/{data.working_days}</td>
                  <td className="num text-data">{number2(task.contribution)}</td>
                  <td className="num text-data">{number2(task.mandays)}<span className="cell-sub">dari estimasi {number2(task.estimated_days)}</span></td>
                </tr>
              ))}
              {data.items.map((item) => (
                <tr key={item.item_id}>
                  <td><span className="cell-title">{itemLabel(item)}</span><span className="cell-sub text-data">{item.item_id} · non-proyek</span></td>
                  <td>–</td>
                  <td className="num text-data">{number2(item.weight)}</td>
                  <td className="num text-data">{item.active_days}/{data.working_days}</td>
                  <td className="num text-data">{number2(item.contribution)}</td>
                  <td className="num text-data">–</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <h4>Pembanding mandays</h4>
      <p>{mandaysText(data)} Mandays membagi rata estimasi task ke hari kerja rencananya, atau ke masa pengerjaan aktual bila task sudah selesai. Task yang lewat rencana tidak menambah mandays di minggu-minggu berikutnya; sisa pengerjaannya tetap terhitung sebagai beban RLI. Angka ini hanya pembanding dan tidak mengubah RLI.</p>
    </div>
  );
}
