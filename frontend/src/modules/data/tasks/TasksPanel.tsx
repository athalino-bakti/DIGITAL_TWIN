import { useCallback, useEffect, useMemo, useState } from 'react';
import { ApiError, isApiUnreachable } from '../../../shared/api/client';
import { PERM } from '../../../shared/auth/permissions';
import { useCan } from '../../../shared/auth/usePermission';
import { formatRange, formatShort, todayIso } from '../availability/dates';
import { Link } from 'react-router-dom';
import { useProjectScope } from '../projectScope';
import { groupBacklog } from './backlog';
import { listComplexityLevels, type ComplexityLevel } from '../complexity/api';
import { listTasks, TASK_STATUSES, TASK_STATUS_LABEL, updateTaskPlanning, updateTaskStatus, type Task, type TaskPlanningInput, type TaskStatus, type TaskStatusInput } from './api';
import { rangeWarning, STORY_POINTS, sumPoints } from './planning';
import { quickChange } from './status';
import { TaskStatusForm } from './TaskStatusForm';

// project: proyek yang dipakai saat data dimuat, supaya hasil proyek lama tidak ditampilkan untuk proyek baru.
type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; tasks: Task[]; project: string };
type Filters = { open_only: boolean };

const OPEN: TaskStatus[] = ['not_started', 'in_progress', 'blocked', 'on_hold', 'in_qa'];

/** Backlog task D-05 per fitur, urut prioritas, dengan ubah status cepat (DIG-36: DIG-163). */
export function TasksPanel() {
  const [projectId] = useProjectScope();
  const [filters, setFilters] = useState<Filters>({ open_only: false });
  const [collapsed, setCollapsed] = useState<ReadonlySet<string>>(new Set());
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const canWrite = useCan(PERM.masterDataWrite);
  // Timeline butuh baseline:read; anggota tim tanpa izin itu tidak diberi tautan ke halaman yang menolaknya.
  const canSeeTimeline = useCan(PERM.baselineRead);
  const [levels, setLevels] = useState<ComplexityLevel[]>([]);
  const [editing, setEditing] = useState<Task | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ tone: 'success' | 'danger'; text: string } | null>(null);

  const refresh = useCallback((signal?: AbortSignal) => {
    listTasks({ project_id: projectId || undefined, status: filters.open_only ? OPEN : undefined }, signal)
      .then((tasks) => setLoad({ state: 'ready', tasks, project: projectId }))
      .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === 'AbortError')) setLoad({ state: 'error' }); });
  }, [filters, projectId]);

  useEffect(() => {
    const controller = new AbortController();
    refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  // Nama dan rentang level. Bila gagal dimuat, backlog tetap tampil dengan ID level.
  useEffect(() => {
    const controller = new AbortController();
    listComplexityLevels(controller.signal).then(setLevels).catch(() => undefined);
    return () => controller.abort();
  }, []);

  // Data proyek lama dianggap masih memuat sejak render pertama setelah proyek diganti (nit review PR #69).
  const view: Load = load.state === 'ready' && load.project !== projectId ? { state: 'loading' } : load;
  const ready = view.state === 'ready';
  const tasks = useMemo(() => (load.state === 'ready' && load.project === projectId ? load.tasks : []), [load, projectId]);
  const groups = useMemo(() => groupBacklog(tasks), [tasks]);
  const toggle = (key: string) => setCollapsed((current) => { const next = new Set(current); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const blocked = tasks.filter((t) => t.status === 'blocked').length;
  const outside = tasks.filter((t) => rangeWarning(t, levels)).length;
  const late = tasks.filter((t) => t.status !== 'done' && t.status !== 'dropped' && t.planned_finish < todayIso()).length;

  function saved(task: Task) {
    // Baris langsung diganti dengan hasil server, lalu daftar dimuat ulang untuk filter.
    setLoad((current) => current.state === 'ready' ? { ...current, tasks: current.tasks.map((t) => (t.task_id === task.task_id ? task : t)) } : current);
    setNotice({ tone: 'success', text: `${task.task_id} sekarang ${TASK_STATUS_LABEL[task.status].toLowerCase()}.` });
    refresh();
  }

  async function quick(task: Task, next: TaskStatus) {
    if (next === task.status) return;
    setNotice(null);
    setSaving(task.task_id);
    try {
      saved(await updateTaskStatus(task.task_id, quickChange(task, next, todayIso())));
    } catch (error) {
      // Aturan yang tidak bisa dipenuhi otomatis: buka form lengkap supaya tanggalnya diisi manual.
      if (error instanceof ApiError && error.status === 422) setEditing({ ...task, status: next });
      else setNotice({ tone: 'danger', text: error instanceof ApiError && !isApiUnreachable(error) ? error.message : 'API belum terhubung. Coba lagi.' });
    } finally {
      setSaving(null);
    }
  }

  async function plan(task: Task, input: TaskPlanningInput) {
    setNotice(null);
    setSaving(task.task_id);
    try {
      const updated = await updateTaskPlanning(task.task_id, input);
      setLoad((current) => current.state === 'ready' ? { ...current, tasks: current.tasks.map((t) => (t.task_id === updated.task_id ? updated : t)) } : current);
    } catch (error) {
      setNotice({ tone: 'danger', text: error instanceof ApiError && !isApiUnreachable(error) ? error.message : 'API belum terhubung. Coba lagi.' });
    } finally {
      setSaving(null);
    }
  }

  async function submit(input: TaskStatusInput) {
    if (!editing) return;
    const task = await updateTaskStatus(editing.task_id, input);
    setEditing(null);
    saved(task);
  }

  const setFilter = <K extends keyof Filters>(key: K, value: Filters[K]) => { setLoad({ state: 'loading' }); setFilters((current) => ({ ...current, [key]: value })); };

  return (
    <section className="module-panel" aria-labelledby="tasks-title">
      <div className="panel-heading">
        <div>
          <h2 id="tasks-title">Backlog task</h2>
          <p className="panel-subtitle">D-05 tasks per fitur, urut prioritas. Jadwal dan Gantt ada di Digital Twin, tab Timeline.</p>
        </div>
      </div>

      <div className="panel-toolbar">
        {ready ? <p className="toolbar-summary"><strong>{tasks.length}</strong> task dalam <strong>{groups.length}</strong> fitur · <strong className={blocked ? 'text-danger' : ''}>{blocked}</strong> terhambat · <strong className={late ? 'text-danger' : ''}>{late}</strong> lewat jadwal · <strong>{outside}</strong> estimasi di luar rentang kompleksitas</p> : <span />}
        <div className="workload-filters">
          <label className="checkbox" htmlFor="task-filter-open">
            <input id="task-filter-open" type="checkbox" checked={filters.open_only} onChange={(e) => setFilter('open_only', e.target.checked)} />
            <span>Belum selesai saja</span>
          </label>
        </div>
      </div>

      {notice && <p className={`inline-notice ${notice.tone}`} role="status">{notice.text}<button type="button" className="link-button" onClick={() => setNotice(null)}>Tutup</button></p>}

      {view.state === 'loading' && <div className="empty-state"><p>Memuat task…</p></div>}
      {view.state === 'error' && (
        <div className="empty-state">
          <h3>Daftar task belum bisa dimuat</h3>
          <p>Pastikan API dan basis data sudah berjalan.</p>
          <button type="button" className="button button-ghost" onClick={() => { setLoad({ state: 'loading' }); refresh(); }}>Coba lagi</button>
        </div>
      )}
      {ready && tasks.length === 0 && (
        <div className="empty-state">
          <h3>{filters.open_only ? 'Tidak ada task yang belum selesai' : projectId ? 'Belum ada task di proyek ini' : 'Belum ada task'}</h3>
          <p>{filters.open_only ? 'Filter "Belum selesai saja" menyembunyikan task yang sudah selesai atau dibatalkan. Hapus centangnya untuk melihat semua task.' : 'Task masuk dari impor Project Plan (DIG-25).'}</p>
        </div>
      )}
      {ready && tasks.length > 0 && (
        <div className="backlog">
          {groups.map((group, index) => {
            // id dari indeks: key kelompok memuat "::" dan spasi nama fitur, jadi tidak sah untuk aria-labelledby.
            const headingId = `backlog-group-${index}`;
            const closed = collapsed.has(group.key);
            const points = sumPoints(group.tasks);
            return (
              <section key={group.key} className="backlog-group" aria-labelledby={headingId}>
                <div className="backlog-group-head">
                  <button type="button" className="gantt-toggle" aria-expanded={!closed} onClick={() => toggle(group.key)}>
                    <span className="gantt-caret" aria-hidden="true">{closed ? '▸' : '▾'}</span>
                    <strong id={headingId}>{group.feature_name}</strong>
                    {!projectId && <span className="cell-sub">{group.project_name}</span>}
                  </button>
                  <span className="backlog-meta">
                    {group.tasks.length} task · {group.estimated_days} hari estimasi · {points.total} SP{points.missing > 0 && ` (${points.missing} belum diisi)`}{!filters.open_only && ` · ${group.done}/${group.tasks.length} selesai`}
                  </span>
                  {canSeeTimeline && <Link className="link-button" to={`/digital-twin/timeline?proyek=${encodeURIComponent(group.project_id)}`}>Lihat di Timeline</Link>}
                </div>
                {!closed && (
                  <ol className="backlog-list">
                    {group.tasks.map((task) => {
                      const late = task.status !== 'done' && task.status !== 'dropped' && task.planned_finish < todayIso();
                      const warning = rangeWarning(task, levels);
                      return (
                        <li key={task.task_id} className={`backlog-item${late ? ' is-late' : ''}`}>
                          <span className="backlog-rank text-data" title="Urutan prioritas">#{task.priority_rank}</span>
                          <span className="backlog-main">
                            <strong className="cell-title">{task.task_name}</strong>
                            <span className="text-data cell-sub">{task.task_id} · {task.required_role_id} · {task.estimated_days} hari · {formatRange(task.planned_start, task.planned_finish)}{task.actual_start && ` · aktual ${formatShort(task.actual_start)} → ${task.actual_finish ? formatShort(task.actual_finish) : '…'}`}{late && ' · lewat jadwal'}{task.dod_fulfilled && ' · DoD terpenuhi'}</span>
                            {warning && <span className="backlog-warning">Estimasi {warning}</span>}
                          </span>
                          <span className="backlog-planning">
                            {canWrite ? (
                              <>
                                <label className="visually-hidden" htmlFor={`task-complexity-${task.task_id}`}>Kompleksitas {task.task_id}</label>
                                <select id={`task-complexity-${task.task_id}`} className="status-select" title="Level kompleksitas" value={task.complexity_id} disabled={saving === task.task_id || levels.length === 0} onChange={(e) => plan(task, { complexity_id: e.target.value })}>
                                  {levels.length === 0 && <option value={task.complexity_id}>{task.complexity_id}</option>}
                                  {levels.map((level) => <option key={level.complexity_id} value={level.complexity_id}>{level.complexity_name}</option>)}
                                </select>
                                <label className="visually-hidden" htmlFor={`task-points-${task.task_id}`}>Story point {task.task_id}</label>
                                <select id={`task-points-${task.task_id}`} className="status-select" title="Story point" value={task.story_points ?? ''} disabled={saving === task.task_id} onChange={(e) => plan(task, { story_points: e.target.value ? Number(e.target.value) : null })}>
                                  <option value="">– SP</option>
                                  {STORY_POINTS.map((value) => <option key={value} value={value}>{value} SP</option>)}
                                </select>
                              </>
                            ) : (
                              <>
                                <span className="status-pill">{levels.find((level) => level.complexity_id === task.complexity_id)?.complexity_name ?? task.complexity_id}</span>
                                <span className="status-pill">{task.story_points ?? '–'} SP</span>
                              </>
                            )}
                          </span>
                          <span className="backlog-status">
                            {canWrite ? (
                              <>
                                <label className="visually-hidden" htmlFor={`task-status-${task.task_id}`}>Status {task.task_id}</label>
                                <select id={`task-status-${task.task_id}`} className={`status-select task-${task.status}`} value={task.status} disabled={saving === task.task_id} onChange={(e) => quick(task, e.target.value as TaskStatus)}>
                                  {TASK_STATUSES.map((status) => <option key={status} value={status}>{TASK_STATUS_LABEL[status]}</option>)}
                                </select>
                              </>
                            ) : (
                              <span className={`status-pill task-${task.status}`}>{TASK_STATUS_LABEL[task.status]}</span>
                            )}
                          </span>
                          {canWrite && (
                            <button type="button" className="button button-ghost" aria-label={`Ubah tanggal ${task.task_id}`} onClick={() => { setNotice(null); setEditing(task); }}>Tanggal</button>
                          )}
                        </li>
                      );
                    })}
                  </ol>
                )}
              </section>
            );
          })}
        </div>
      )}

      {editing && <TaskStatusForm task={editing} onSubmit={submit} onClose={() => setEditing(null)} />}
    </section>
  );
}
