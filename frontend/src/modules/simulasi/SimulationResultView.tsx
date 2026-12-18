import { useEffect, useState } from 'react';
import { Button, Modal } from '../../shared/ui';
import type { SimulationResult, ProjectResult, MemberResult, TaskResult } from './simulationTypes';
import { getProjectDrilldown, getMemberDrilldown } from './simulationApi';
import { SimulationGantt } from './SimulationGantt';
import { MemberLoadHeatmap, percent } from './MemberLoadHeatmap';
import { RangeComparison, formatValue } from './ReplicationRange';
import './simulationResult.css';
const date = (v: string | null) => v ? new Intl.DateTimeFormat("id-ID", {day:"numeric",month:"short",year:"numeric",timeZone:"UTC"}).format(new Date(v+"T00:00:00Z")) : "—";
type Detail = {title:string; tasks:TaskResult[]; member?:MemberResult; project?:ProjectResult};
export function SimulationResultView({run, workspace = false, workloadRequest = 0}:{run:SimulationResult; workspace?:boolean; workloadRequest?:number}) {
 const [activeView,setActiveView]=useState<'schedule'|'workload'|'impact'>('schedule');
 useEffect(()=>{if(workloadRequest) setActiveView('workload');},[workloadRequest]);
 const [detail,setDetail]=useState<Detail|null>(null);
 const [loading,setLoading]=useState(false);
 const [error,setError]=useState('');
 const [projectMode,setProjectMode]=useState<'summary'|'risk'>('summary');
 const risk=!!run.replication && projectMode==='risk';
 const [affectedOnly,setAffectedOnly]=useState(false);
 async function project(p:ProjectResult) {
  setLoading(true);setError('');setDetail({title:p.project_name,project:p,tasks:[]});
  try { const data=run.saved?await getProjectDrilldown(run.scenario.scenario_id,p.project_id):null;
   if(data && data.run_id!==run.run_id) throw new Error('Hasil tersimpan telah berubah. Muat ulang halaman.');
   setDetail({title:p.project_name,project:p,tasks:data?.tasks??run.tasks.filter(t=>t.project_id===p.project_id)});
  } catch(e){setError(e instanceof Error?e.message:'Gagal memuat detail.');} finally{setLoading(false);}
 }
 async function member(m:MemberResult) {
  setLoading(true);setError('');setDetail({title:m.resource_name,tasks:[],member:m});
  try {const data=run.saved?await getMemberDrilldown(run.scenario.scenario_id,m.resource_id):null;
   if(data && data.run_id!==run.run_id) throw new Error('Hasil tersimpan telah berubah. Muat ulang halaman.');
   setDetail({title:m.resource_name,member:data?.member??m,tasks:data?.tasks??run.tasks.filter(t=>t.baseline?.owner===m.resource_id||t.scenario?.owner===m.resource_id||m.days.some(d=>d.scenario_tasks.includes(t.task_id)))});
  } catch(e){setError(e instanceof Error?e.message:'Gagal memuat detail.');} finally{setLoading(false);}
 }
 return <div className="sr-result">{!workspace && <SimulationMetrics run={run} onWorkload={()=>setActiveView('workload')}/>}
 <div className="sr-view-switch" role="group" aria-label="Tampilan hasil simulasi">
 {([['schedule','Jadwal'],['workload','Beban Anggota'],['impact','Dampak & Catatan']] as const).map(([id,label])=><button key={id} type="button" aria-pressed={activeView===id} onClick={()=>setActiveView(id)}>{label}</button>)}
 </div>
 <div className="sr-view-panel" hidden={activeView!=='impact'}>
 <ImpactMetrics run={run}/><section className="sr-block"><div className="sr-heading"><h3>Dampak terhadap proyek</h3><label><input type="checkbox" checked={affectedOnly} onChange={e=>setAffectedOnly(e.target.checked)}/> Hanya terdampak</label></div>{run.replication && <><div className="sr-switch" role="group" aria-label="Tampilan proyek"><button type="button" aria-pressed={!risk} onClick={()=>setProjectMode('summary')}>Ringkasan dampak</button><button type="button" aria-pressed={risk} onClick={()=>setProjectMode('risk')}>Analisis risiko (Monte Carlo)</button></div>{risk && <p className="sr-muted">Berdasarkan {run.replication.runs} percobaan Monte Carlo. Rentang P10–P90 menggambarkan sekitar 80% bagian tengah hasil, bukan jaminan.</p>}</>}<div className="sr-scroll"><table className="data-table sr-table"><thead><tr><th>Proyek</th>{risk ? <><th>Perkiraan selesai awal (P50)</th><th>Perkiraan selesai skenario (P50)</th><th>Rentang selesai skenario (P10–P90)</th></> : <><th>Pergeseran (hari kerja)</th><th>Task terdampak</th><th>Status target</th></>}</tr></thead><tbody>{run.projects.filter(p=>!affectedOnly||p.affected).map(p=><tr key={p.project_id}><td><button className="sr-link" onClick={()=>void project(p)}>{p.project_name} <span aria-hidden="true">›</span></button>{p.affected&&<small> · Terdampak</small>}</td>{risk ? <><td>{formatValue(p.replication?.baseline_completion.median)}</td><td>{formatValue(p.replication?.scenario_completion.median)}</td><td>{p.replication ? `${formatValue(p.replication.scenario_completion.p10)} – ${formatValue(p.replication.scenario_completion.p90)}` : '—'}</td></> : <><td className={p.completion_shift && p.completion_shift > 0 ? 'sr-late' : ''}>{p.completion_shift == null ? '—' : `${p.completion_shift > 0 ? '+' : ''}${p.completion_shift}`}</td><td>{p.affected_task_count}</td><td><span className={`sr-status ${p.scenario.on_target === false ? "late" : p.scenario.on_target === true ? "good" : "neutral"}`}>{p.scenario.on_target === true ? "Tercapai" : p.scenario.on_target === false ? "Terlewat" : "Belum diketahui"}</span></td></>}</tr>)}</tbody></table></div></section>

 <section className="sr-block"><h3>Peringatan & catatan</h3>{!run.warnings.length&&!run.notes.length?<p>Tidak ada peringatan atau catatan.</p>:<ul>{run.warnings.map((w,i)=><li key={i}>{w.run}: {w.message}</li>)}{run.notes.map((n,i)=><li key={`n${i}`}>{n}</li>)}</ul>}</section>
 </div>
 <div className="sr-view-panel sr-schedule-panel" hidden={activeView!=='schedule'}><SimulationGantt tasks={run.tasks} projects={run.projects}/></div>
 <div className="sr-view-panel sr-workload-panel" hidden={activeView!=='workload'}><MemberLoadHeatmap members={run.members} runs={run.replication?.runs} onSelect={m=>void member(m)}/></div>
 <Modal open={detail!==null} onClose={()=>{if(!loading)setDetail(null)}} title={detail?.title??'Detail'} size="lg" footer={<Button variant="outline" disabled={loading} onClick={()=>setDetail(null)}>Tutup</Button>}>
 {loading?<p role="status">Memuat detail...</p>:error?<p role="alert">{error}</p>:detail&&<>{detail.project && <section className="sr-block"><h3>Jadwal proyek</h3><p>Target: {date(detail.project.scenario.target_launch_date)} · Kondisi awal: {date(detail.project.baseline.completion)} · Skenario: {date(detail.project.scenario.completion)}</p>{detail.project.replication && <><h4>Perkiraan selesai (Monte Carlo)</h4><RangeComparison baseline={detail.project.replication.baseline_completion} scenario={detail.project.replication.scenario_completion}/><h4>Schedule Variance (hari kerja, + = terlambat)</h4><RangeComparison baseline={detail.project.replication.baseline_sv} scenario={detail.project.replication.scenario_sv}/></>}</section>}{detail.member&&<div className="sr-scroll sr-member-detail"><table className="data-table sr-table"><thead><tr><th>Tanggal</th><th>Baseline</th><th>Skenario</th><th>Kapasitas</th><th>Task</th></tr></thead><tbody>{detail.member.days.map(d=><tr key={d.day}><td>{d.day}</td><td>{percent(d.baseline_load)}</td><td className={d.over_capacity?'sr-heat overload':''}>{percent(d.scenario_load)}</td><td>{d.scenario_capacity.toFixed(1)}</td><td>{d.scenario_tasks.join(', ')||'—'}</td></tr>)}</tbody></table></div>}{detail.member && run.replication && <MemberLoadHeatmap members={[detail.member]} runs={run.replication.runs} onSelect={()=>{}}/>}<SimulationGantt tasks={detail.tasks}/></>}
 </Modal></div>;
}

function ImpactMetrics({run}:{run:SimulationResult | null}) {
 const metrics=[['Proyek terdampak',run?.summary.affected_projects],['Task terdampak',run?.summary.affected_tasks],['Anggota terdampak',run?.summary.affected_members],['Task tidak terjadwal',run?.summary.unscheduled_tasks],['Anggota overload',run?.summary.overloaded_members]] as const;
 return <div className="sr-metrics">{metrics.map(([label,value])=><article className="sr-block" key={label}><span className="sr-muted">{label}</span><strong>{value ?? '—'}</strong></article>)}</div>;
}

export function SimulationMetrics({run,onWorkload}:{run:SimulationResult | null; onWorkload:()=>void}) {
 const format=(value:number|null|undefined,unit:string)=>value==null?'—':new Intl.NumberFormat('id-ID',{maximumFractionDigits:3, ...(unit==='probability'||unit==='ratio'?{style:'percent'}:{})}).format(value)+(unit==='working_days'?' hari':'');
 const names: Record<string,string> = {
  schedule_variance:'Schedule Variance', on_time_probability:'On-Time Launch Probability',
  cascade_delay_impact:'Cascade Delay Impact', resource_load_index:'Resource Load Index',
  overload_flags:'Overload Flag', workload_balance_index:'Workload Balance Index',
  sustained_overload_indicator:'Sustained Overload Indicator', estimate_accuracy_ratio:'Estimate Accuracy Ratio',
  rework_rate:'Rework Rate', blocked_ratio:'Blocked Time Ratio', reallocated_ratio:'Reallocated Time Ratio',
 };
 const groups = [
  {label:'Jadwal',items:[['schedule_variance','SV'],['on_time_probability','OTLP'],['cascade_delay_impact','CDI']]},
  {label:'Beban kerja',items:[['resource_load_index','RLI'],['overload_flags','OF'],['workload_balance_index','WBI'],['sustained_overload_indicator','SOI']]},
  {label:'Efisiensi',items:[['estimate_accuracy_ratio','EAR'],['rework_rate','RR'],['blocked_ratio','BTR'],['reallocated_ratio','RTR']]},
 ];
 if(!run) return null;
 return <section className="sr-kpi-summary" aria-label="Ringkasan 11 KPI">
  <div className="sr-heading"><h3>Ringkasan KPI</h3><span className="sr-muted">{run.replication?'Monte Carlo · median / proporsi replikasi':'Deterministik'}</span></div>
  <div className="sr-kpi-groups">{groups.map(group=><section key={group.label} className="sr-kpi-group"><h4>{group.label}</h4><div className="sr-kpi-grid">{group.items.map(([key,short])=>{
   const k=run.kpis?.find(item=>item.key===key);
   const name=names[key]??k?.label??short;
   const explanation=key==='resource_load_index'?'RLI mingguan setiap anggota: bandingkan kondisi awal dan skenario pada tab Beban Anggota.':k?.definition;
   const info=explanation && <span className="sr-kpi-info" tabIndex={0} aria-label={`Keterangan ${name}: ${explanation}`}>ⓘ<span className="sr-kpi-tooltip" role="tooltip">{explanation}</span></span>;
   const heading=<div className="sr-kpi-label"><span className="sr-kpi-abbr">{short}</span><span className="sr-kpi-name">{name}</span></div>;
   if(key==='resource_load_index') return <article className="sr-block sr-kpi-card" key={key}>{heading}{info}<strong>Per anggota</strong><button type="button" className="sr-kpi-link" onClick={onWorkload}>Lihat beban anggota ›</button></article>;
   const unit=key==='estimate_accuracy_ratio'?'index':k?.unit??'';
   const available=k?.scenario!=null && k.baseline!=null;
   return <article className="sr-block sr-kpi-card" key={key} >{heading}<strong>{format(k?.scenario,unit)}</strong><small>Awal: {format(k?.baseline,unit)}</small><small className={available?`sr-kpi-${k?.status}`:''}>{!available?'Tidak tersedia':k?.status==='better'?'↑ Membaik':k?.status==='worse'?'↓ Memburuk':'— Tetap'}</small>{info}</article>;
  })}</div></section>)}</div>
 </section>;
}
