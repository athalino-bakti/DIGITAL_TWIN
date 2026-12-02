import { describe, expect, it } from 'vitest';

import { getBaselineOptions } from './baselineOptions';
import { heatClass } from './MemberLoadHeatmap';
import type { Baseline, BaselineProject } from './types';

const project = (id: string, status: string): BaselineProject => ({
  project_id: id,
  project_name: `Proyek ${id}`,
  process_owner: 'Unit Uji',
  priority_rank: 1,
  start_date: '2026-01-05',
  target_launch_date: '2026-06-30',
  actual_launch_date: null,
  status,
  dor_fulfilled: true,
} as BaselineProject);

const baseline = {
  projects: [
    project('PRJ-001', 'released'),
    project('PRJ-002', 'development'),
    project('PRJ-003', 'planning'),
    project('PRJ-004', 'on_hold'),
    project('PRJ-005', 'testing'),
  ],
  roles: [],
  resources: [],
  tasks: [],
  assignments: [],
  task_dependencies: [],
} as unknown as Baseline;

const values = (options: { value: string }[] | null) => options?.map((option) => option.value);

describe('pilihan proyek', () => {
  it('change request hanya untuk proyek aktif', () => {
    // Task tambahan di proyek rilis atau on hold tidak pernah dijadwalkan mesin simulasi.
    const options = getBaselineOptions('project_id', baseline, 'change_request', {});
    expect(values(options)).toEqual(['PRJ-002', 'PRJ-003', 'PRJ-005']);
  });

  it('priority change tetap dapat mengaktifkan proyek on hold', () => {
    const options = getBaselineOptions('project_id', baseline, 'priority_change', {});
    expect(values(options)).toEqual(['PRJ-002', 'PRJ-003', 'PRJ-004', 'PRJ-005']);
  });
});

describe('warna heatmap RLI', () => {
  it('mengikuti kategori heatmap Digital Twin', () => {
    expect(heatClass(0.49, false)).toBe('low');
    expect(heatClass(0.5, false)).toBe('medium');
    expect(heatClass(0.79, false)).toBe('medium');
    expect(heatClass(0.8, false)).toBe('high');
    // 1.0 tepat di threshold masih penuh, bukan overload.
    expect(heatClass(1.0, false)).toBe('high');
    expect(heatClass(1.2, true)).toBe('overload');
    expect(heatClass(0, false)).toBe('idle');
    expect(heatClass(null, false)).toBe('missing');
  });
});
