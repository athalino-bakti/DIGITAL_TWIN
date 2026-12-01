import type { Task } from './api';

/** Satu kelompok backlog: satu fitur dalam satu proyek, seperti epic di Jira atau list di Trello. */
export type BacklogGroup = {
  key: string;
  project_id: string;
  project_name: string;
  feature_name: string;
  tasks: Task[];
  done: number;
  estimated_days: number;
  /** Prioritas tertinggi (angka terkecil) di kelompok ini, dipakai untuk mengurutkan kelompok. */
  top_rank: number;
};

const CLOSED = new Set(['done', 'dropped']);
const NO_FEATURE = 'Tanpa fitur';

const byRank = (a: Task, b: Task) => a.priority_rank - b.priority_rank || a.planned_start.localeCompare(b.planned_start) || a.task_id.localeCompare(b.task_id);

/**
 * Susun task menjadi backlog: dikelompokkan per proyek lalu per fitur, kelompok diurutkan dari
 * prioritas tertinggi, dan task di dalamnya diurutkan menurut priority_rank.
 */
export function groupBacklog(tasks: readonly Task[]): BacklogGroup[] {
  const groups = new Map<string, BacklogGroup>();
  for (const task of tasks) {
    const feature = task.feature_name?.trim() || NO_FEATURE;
    const key = `${task.project_id}::${feature}`;
    let group = groups.get(key);
    if (!group) {
      group = { key, project_id: task.project_id, project_name: task.project_name, feature_name: feature, tasks: [], done: 0, estimated_days: 0, top_rank: Number.POSITIVE_INFINITY };
      groups.set(key, group);
    }
    group.tasks.push(task);
    if (CLOSED.has(task.status)) group.done += 1;
    group.estimated_days += task.estimated_days ?? 0;
    group.top_rank = Math.min(group.top_rank, task.priority_rank);
  }
  const list = [...groups.values()];
  for (const group of list) group.tasks.sort(byRank);
  return list.sort((a, b) => a.project_id.localeCompare(b.project_id) || a.top_rank - b.top_rank || a.feature_name.localeCompare(b.feature_name));
}
