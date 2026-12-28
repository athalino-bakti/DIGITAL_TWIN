import { useEffect, useState } from 'react';
import { Navigate, NavLink, useParams } from 'react-router-dom';
import { useAuth } from '../../shared/auth/AuthProvider';
import { allowed } from '../../shared/auth/permissions';
import { FeatureInfo } from '../../shared/components/FeatureInfo';
import { UsageFlow } from '../../shared/components/UsageFlow';
import { AliasesPanel } from './aliases/AliasesPanel';
import { AvailabilityPanel } from './availability/AvailabilityPanel';
import { HolidaysPanel } from './availability/HolidaysPanel';
import { ChangeEventsPanel } from './changes/ChangeEventsPanel';
import { ComplexityPanel } from './complexity/ComplexityPanel';
import { ConflictsPanel } from './conflicts/ConflictsPanel';
import { ProjectPlanImportPanel } from './imports/ProjectPlanImportPanel';
import { DATA_INFO } from './info';
import { MyTasksPanel } from './my-tasks/MyTasksPanel';
import { listProjects, type Project } from './projects/api';
import { ProjectsPanel } from './projects/ProjectsPanel';
import { PROJECT_SCOPED_VIEWS, useProjectScope, withProject } from './projectScope';
import { QualityPanel } from './quality/QualityPanel';
import { TrelloListsPanel } from './trello-lists/TrelloListsPanel';
import { ResourcesPanel } from './resources/ResourcesPanel';
import { RolesPanel } from './resources/RolesPanel';
import { TasksPanel } from './tasks/TasksPanel';
import { dataViews, groupViews } from './views';
import { WorkloadPanel } from './workload/WorkloadPanel';

export function DataPage() {
  const { view } = useParams();
  const { user } = useAuth();
  const views = allowed(dataViews, user);
  const [projectId, setProjectId] = useProjectScope();
  const [projects, setProjects] = useState<Project[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    listProjects(controller.signal).then(setProjects).catch(() => setProjects([]));
    return () => controller.abort();
  }, []);

  if (views.length === 0) return null; // tidak terjadi: /data sudah dijaga RequirePermission
  // Tab yang tidak dikenal atau tidak boleh dibuka dialihkan ke tab pertama yang boleh.
  if (!views.some((item) => item.key === view)) return <Navigate to={withProject(`/data/${views[0].key}`, projectId)} replace />;
  const scoped = PROJECT_SCOPED_VIEWS.has(view ?? '');
  return <>
    <UsageFlow />
    {/* Pengelolaan per proyek (umpan balik dosen pembimbing): satu pilihan proyek berlaku untuk semua tab yang per proyek. */}
    <div className="project-scope" role="group" aria-label="Proyek yang dikelola">
      <label htmlFor="data-project-scope" className="project-scope-label">Proyek</label>
      <select id="data-project-scope" className="workload-select" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
        <option value="">Semua proyek</option>
        {projects.map((p) => <option key={p.project_id} value={p.project_id}>{p.project_id} · {p.project_name}</option>)}
      </select>
      <span className="project-scope-hint">{scoped ? 'Isi tab ini mengikuti proyek yang dipilih.' : 'Tab ini berlaku lintas proyek.'}</span>
    </div>
    <nav className="tab-groups" aria-label="Tampilan Data">
      {groupViews(views).map((group) => (
        <div key={group.key} className="tab-group" role="group" aria-labelledby={`tab-group-${group.key}`}>
          <span id={`tab-group-${group.key}`} className="tab-group-label">{group.label}</span>
          <div className="tab-group-items">
            {group.views.map((item) => <NavLink key={item.key} to={withProject(`/data/${item.key}`, projectId)} className={({ isActive }) => isActive ? 'tab active' : 'tab'}>{item.label}{PROJECT_SCOPED_VIEWS.has(item.key) && <span className="tab-scope" aria-hidden="true" title="Per proyek">•</span>}</NavLink>)}
          </div>
        </div>
      ))}
    </nav>
    {view && DATA_INFO[view] && <FeatureInfo key={view} info={DATA_INFO[view]} />}
    {view === 'proyek' && <ProjectsPanel />}
    {view === 'anggota' && <ResourcesPanel />}
    {view === 'peran' && <RolesPanel />}
    {view === 'task' && <TasksPanel />}
    {view === 'beban' && <WorkloadPanel />}
    {view === 'perubahan' && <ChangeEventsPanel />}
    {view === 'kompleksitas' && <ComplexityPanel />}
    {view === 'ketersediaan' && <AvailabilityPanel />}
    {view === 'libur' && <HolidaysPanel />}
    {view === 'kualitas' && <QualityPanel />}
    {view === 'impor' && <ProjectPlanImportPanel />}
    {view === 'alias' && <AliasesPanel />}
    {view === 'trello' && <TrelloListsPanel />}
    {view === 'konflik' && <ConflictsPanel />}
    {view === 'task-saya' && <MyTasksPanel />}
  </>;
}
