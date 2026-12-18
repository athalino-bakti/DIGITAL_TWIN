import { StatisticsDrawer } from './StatisticsDrawer';
import { useState } from 'react';
import { RangeComparison, formatValue } from './ReplicationRange';
import type { MemberResult } from './simulationTypes';
export const percent = (n: number | null | undefined) => n == null ? '—' : `${Math.round(n * 100)}%`;
/** Resource Load Index (FR-04.3), formula modul Digital Twin; 1.0 = threshold Overload Flag. */
export const rli = (n: number | null | undefined) => n == null ? '—' : n.toFixed(2);
/** Kategori sama dengan heatmap Digital Twin (`rli_config.CATEGORIES`): rendah < 0.50 <= sedang
 * < 0.80 <= penuh <= 1.00 < overload. Overload ditentukan backend terhadap threshold. */
export function heatClass(load: number | null | undefined, overloaded: boolean | undefined) {
  if (overloaded) return 'overload';
  if (load == null) return 'missing';
  if (load === 0) return 'idle';
  if (load >= .8) return 'high';
  if (load >= .5) return 'medium';
  return 'low';
}
export function MemberLoadHeatmap({members,onSelect,runs}:{members:MemberResult[];runs?:number;onSelect:(member:MemberResult)=>void}) {
 const [side,setSide] = useState<'both'|'baseline'|'scenario'>('both');
 const [metric,setMetric] = useState<'load'|'median'|'risk'>('load');
 const [selection,setSelection]=useState<{id:string;week:string}|null>(null);
 const member=members.find(m=>m.resource_id===selection?.id);
 const period=member?.periods.find(p=>p.period_start===selection?.week);
 const detail=runs ? period?.replication : null;
 const active = runs ? metric : 'load';
 const weeks = [...new Set(members.flatMap(m=>m.periods.map(p=>p.period_start)))].sort();
 const fmt = (v: unknown) => typeof v === 'number' ? rli(v) : '—';
 return <section className="sr-block">
 <h3>Beban anggota per minggu</h3>
 <div className="sr-switch" role="group" aria-label="Kondisi beban">{(['both','baseline','scenario'] as const).map((key,i)=><button key={key} type="button" aria-pressed={side===key} onClick={()=>setSide(key)}>{['Bandingkan','Baseline','Skenario'][i]}</button>)}</div>
 {runs ? <div className="sr-switch" role="group" aria-label="Metrik beban">{(['load','median','risk'] as const).map((key,i)=><button key={key} type="button" aria-pressed={active===key} onClick={()=>setMetric(key)}>{['RLI simulasi','Perkiraan RLI (P50)','Risiko overload'][i]}</button>)}</div> : null}
 <p className="sr-muted">{active==='risk'?'Persentase percobaan Monte Carlo dengan Resource Load Index minggu tersebut di atas threshold (Overload Flag).':active==='median'?'Perkiraan tengah (P50) Resource Load Index dari percobaan Monte Carlo. Warna menunjukkan tingkat beban, bukan status overload.':'Resource Load Index (RLI) mingguan baseline dan/atau skenario, dengan formula dan kategori yang sama dengan heatmap Digital Twin. Merah = RLI di atas threshold (Overload Flag).'} Klik nama anggota untuk detail. {runs ? 'Klik sel untuk melihat statistik periode.' : null}</p>
 {<div className="sr-legend">{(active==='risk'?[['missing','Tidak ada data'],['idle','0%'],['risk-low','> 0–< 25%'],['risk-mid','25–< 50%'],['risk-high','≥ 50%']]:[['missing','Tidak ada data'],['idle','0'],['low','Rendah (< 0.50)'],['medium','Sedang (0.50–< 0.80)'],['high','Penuh (0.80–1.00)'],...(active==='load'?[['overload','Overload (> threshold)']]:[])]).map(([key,label])=><span key={key}><i className={`sr-heat ${key}`}/>{label}</span>)}</div>}
 <div className={`sr-drawer-layout ${detail ? 'is-open' : ''}`}><div className="sr-scroll"><table className="data-table sr-table sr-member-heatmap"><thead><tr><th>Anggota</th>{side==='both' && <th>Kondisi</th>}{weeks.map(w=><th key={w}>{w.slice(5)}</th>)}</tr></thead><tbody>{members.flatMap(m=>(side==='both'?['baseline','scenario'] as const:[side]).map(condition=><tr key={`${m.resource_id}-${condition}`} className={side==='both' && condition==='baseline' ? 'sr-member-start' : undefined}>{(side!=='both' || condition==='baseline') && <td className="sr-member-name" rowSpan={side==='both'?2:1}><button type="button" className="sr-link" onClick={()=>onSelect(m)}>{m.resource_name}</button></td>}{side==='both' && <td className="sr-member-condition">{condition==='baseline'?'Baseline':'Skenario'}</td>}{weeks.map(w=>{
 const p=m.periods.find(x=>x.period_start===w); const r=p?.replication;
 const baseline=condition==='baseline';
 const risk=r && runs ? (baseline?r.baseline_overloaded_runs:r.scenario_overloaded_runs)/runs : null;
 const rawMedian=r?.[condition].median;
 const median=typeof rawMedian==='number'?rawMedian:null;
 const overloaded=baseline?p?.baseline_overloaded:p?.overloaded;
 const value=active==='risk'?risk:active==='median'?median:baseline?p?.baseline_rli:p?.scenario_rli;
 const color=active==='risk'?(risk==null?'missing':risk===0?'idle':risk<.25?'risk-low':risk<.5?'risk-mid':'risk-high'):heatClass(value,active==='load'&&overloaded);
 const label=(active==='risk'?percent(value):rli(value))+(active==='load'&&overloaded?' !':'');
 return <td key={w} className={`sr-heat ${color}`}>{r && runs ? <button type="button" className="sr-cell-trigger" aria-label={`${m.resource_name}, ${condition}, ${w}, ${label}, lihat detail`} aria-pressed={selection?.id===m.resource_id && selection?.week===w} onClick={()=>setSelection({id:m.resource_id,week:w})}>{label}</button> : label}</td>;
 })}</tr>))}</tbody></table></div>{detail && period && member && runs && <StatisticsDrawer title="Detail beban anggota" onClose={()=>setSelection(null)}><strong>{member.resource_name}</strong><p className="sr-muted">{formatValue(period.period_start)} – {formatValue(period.period_end)} · {runs} percobaan Monte Carlo</p><section><RangeComparison baseline={detail.baseline} scenario={detail.scenario} format={fmt} extra={[["Simulasi utama",rli(period.baseline_rli),rli(period.scenario_rli)],["Risiko overload",`${percent(detail.baseline_overloaded_runs/runs)} (${detail.baseline_overloaded_runs}/${runs})`,`${percent(detail.scenario_overloaded_runs/runs)} (${detail.scenario_overloaded_runs}/${runs})`]]}/></section></StatisticsDrawer>}</div></section>;
}
