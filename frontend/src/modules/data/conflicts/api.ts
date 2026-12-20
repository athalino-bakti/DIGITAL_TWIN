import { apiGet, apiPost } from '../../../shared/api/client';

/** Konflik perubahan manual vs impor Project Plan (DIG-242). Nilai berupa teks kontrak D-05. */
export type ConflictField = {
  field: string;
  current: string | null;
  incoming: string | null;
  /** Terisi bila kolom ini hanya ikut ditahan karena kolom kelompok status lain konflik. */
  held_with: string | null;
  source: string;
  changed_at: string;
  changed_by: string | null;
};

export type TaskConflict = {
  task_id: string;
  task_name: string;
  project_id: string;
  import_job_id: number;
  fields: ConflictField[];
};

export type Resolution = 'kept' | 'import_taken';

export const listConflicts = (projectId: string, signal?: AbortSignal) =>
  apiGet<TaskConflict[]>(projectId ? `/data/task-conflicts?project_id=${encodeURIComponent(projectId)}` : '/data/task-conflicts', signal);

export const resolveConflict = (taskId: string, field: string, resolution: Resolution) =>
  apiPost<TaskConflict[]>(`/data/task-conflicts/${taskId}`, { field, resolution });
