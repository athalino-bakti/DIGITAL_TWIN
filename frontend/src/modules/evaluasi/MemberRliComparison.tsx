import { useState } from 'react';
import { Select } from '../../shared/ui';
import { heatClass } from '../simulasi/MemberLoadHeatmap';
import '../simulasi/simulationResult.css';
import type { SimulationResult } from '../simulasi/simulationTypes';
import type { ScenarioComparison } from './evaluationTypes';
const fmt = (v: number | null | undefined) => v == null ? '—' : new Intl.NumberFormat('id-ID', { minimumFractionDigits: 3, maximumFractionDigits: 3 }).format(v);
const dateLabel = (value: string) => new Intl.DateTimeFormat('id-ID', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`));
const legend = [['missing', 'Tidak ada data'], ['idle', '0'], ['low', 'Rendah (< 0,50)'], ['medium', 'Sedang (0,50–< 0,80)'], ['high', 'Penuh (0,80–1,00)'], ['overload', 'Overload (> threshold)']];
export function MemberRliComparison({ runs, result }: { runs: SimulationResult[]; result: ScenarioComparison }) {
  const columns = result.evaluations.flatMap((e, i) => {
    const run = runs.find(r => r.run_id === e.run_id);
    return run ? [{ run, label: `S${i + 1}` }] : [];
  });
  const weeks = [...new Set(columns.flatMap(({ run }) => run.members.flatMap(m => m.periods.map(p => p.period_start))))].sort();
  const [selected, setSelected] = useState('');
  const week = weeks.includes(selected) ? selected : weeks[0] ?? '';
  const members = new Map<string, string>();
  columns.forEach(({ run }) => run.members.forEach(m => members.set(m.resource_id, m.resource_name)));
  return <section className="eval-kpi eval-rli"><h2>RLI per anggota</h2>
    <p>RLI mingguan deterministik, termasuk pada run Monte Carlo. Baseline ditampilkan per run agar perbedaan periode tidak disamarkan. — berarti tidak tersedia atau anggota tidak bekerja.</p>
    {weeks.length ? <><div className="eval-rli-period"><Select label="Minggu mulai" value={week} onChange={e => setSelected(e.target.value)} options={weeks.map(w => ({ value: w, label: dateLabel(w) }))} /></div>
    <div className="sr-legend">{legend.map(([key,label]) => <span key={key}><i className={`sr-heat ${key}`} />{label}</span>)}</div>
    <div className="eval-kpi-scroll" tabIndex={0} role="region" aria-label="Perbandingan RLI mingguan"><table className="eval-kpi-table eval-rli-table"><thead><tr><th rowSpan={2}>Anggota</th>{columns.map(({run,label}) => <th key={label} colSpan={2} scope="colgroup" title={run.scenario.name}>{label}</th>)}</tr><tr>{columns.map(({label}) => <th key={`${label}-base`}>Baseline</th>).flatMap((cell,i) => [cell,<th key={`${columns[i].label}-scenario`}>Skenario</th>])}</tr></thead><tbody>
    {[...members].map(([id,name]) => <tr key={id}><th scope="row">{name} <small>{id}</small></th>{columns.flatMap(({run,label}) => {
      const p = run.members.find(m => m.resource_id === id)?.periods.find(p => p.period_start === week);
      return [<td key={`${label}-base`}><span className={`sr-heat ${heatClass(p?.baseline_rli, p?.baseline_overloaded)}`}>{fmt(p?.baseline_rli)}{p?.baseline_overloaded ? " !" : ""}</span></td>,<td key={`${label}-scenario`}><span className={`sr-heat ${heatClass(p?.scenario_rli, p?.overloaded)}`}>{fmt(p?.scenario_rli)}{p?.overloaded ? " !" : ""}</span></td>];
    })}</tr>)}
    </tbody></table></div></> : <p>Data RLI mingguan tidak tersedia.</p>}
  </section>;
}
