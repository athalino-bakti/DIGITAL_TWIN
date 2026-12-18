import { describe, expect, it } from 'vitest';
import type { Task } from './api';
import { groupBacklog } from './backlog';

const task = (over: Partial<Task>): Task => ({
  task_id: 'TSK-0001', project_id: 'PRJ-001', project_name: 'Alpha', feature_name: 'Login', task_name: 'Task',
  required_role_id: 'ROL-01', complexity_id: 'CPX-01', priority_rank: 1, estimated_days: 1, phase: 'development',
  planned_start: '2026-11-01', planned_finish: '2026-11-02', actual_start: null, actual_finish: null,
  status: 'not_started', qa_reject_count: 0, dod_fulfilled: false, story_points: null, ...over,
});

describe('groupBacklog', () => {
  it('mengelompokkan per proyek dan fitur, diurutkan menurut prioritas', () => {
    const groups = groupBacklog([
      task({ task_id: 'TSK-0003', feature_name: 'Laporan', priority_rank: 5 }),
      task({ task_id: 'TSK-0002', feature_name: 'Login', priority_rank: 3, status: 'done', estimated_days: 2 }),
      task({ task_id: 'TSK-0001', feature_name: 'Login', priority_rank: 2 }),
      task({ task_id: 'TSK-0004', project_id: 'PRJ-000', project_name: 'Nol', feature_name: 'Lain', priority_rank: 9 }),
    ]);
    expect(groups.map((g) => g.key)).toEqual(['PRJ-000::Lain', 'PRJ-001::Login', 'PRJ-001::Laporan']);
    const login = groups[1];
    expect(login.tasks.map((t) => t.task_id)).toEqual(['TSK-0001', 'TSK-0002']);
    expect(login.done).toBe(1);
    expect(login.estimated_days).toBe(3);
  });

  it('task tanpa nama fitur masuk ke kelompok "Tanpa fitur"', () => {
    const [group] = groupBacklog([task({ feature_name: '  ' })]);
    expect(group.feature_name).toBe('Tanpa fitur');
  });
});
