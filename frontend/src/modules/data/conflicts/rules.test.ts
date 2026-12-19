import { describe, expect, it } from 'vitest';
import type { ConflictField, TaskConflict } from './api';

import { showValue, trigger, units } from './rules';

const STATUS = { in_progress: 'Dikerjakan' };

const field = (name: string, held_with: string | null = null): ConflictField => ({
  field: name, current: null, incoming: null, held_with, source: 'status_update', changed_at: '2026-12-18T10:00:00Z', changed_by: 'Sari',
});

const conflict = (fields: ConflictField[]): TaskConflict => ({ task_id: 'TSK-0001', task_name: 'API cuti', project_id: 'PRJ-001', import_job_id: 3, fields });

describe('showValue', () => {
  it('memakai label status, Ya/Tidak, dan tanggal panjang', () => {
    expect(showValue('status', 'on_hold', STATUS)).toBe('on_hold');
    expect(showValue('status', 'in_progress', STATUS)).toBe('Dikerjakan');
    expect(showValue('dod_fulfilled', 'true', STATUS)).toBe('Ya');
    expect(showValue('dod_fulfilled', 'false', STATUS)).toBe('Tidak');
    expect(showValue('actual_finish', null, STATUS)).toBe('–');
    expect(showValue('actual_start', '2026-11-02', STATUS)).toMatch(/2026/);
    expect(showValue('priority_rank', '3', STATUS)).toBe('3');
  });
});

describe('units', () => {
  it('kelompok status jadi satu unit, kolom lain sendiri-sendiri', () => {
    const result = units(conflict([field('status', 'dod_fulfilled'), field('priority_rank'), field('dod_fulfilled'), field('actual_finish', 'dod_fulfilled')]));
    expect(result.map((u) => [u.key, u.fields.map((f) => f.field)])).toEqual([
      ['status', ['status', 'dod_fulfilled', 'actual_finish']],
      ['priority_rank', ['priority_rank']],
    ]);
  });

  it('pemicu adalah kolom yang tidak hanya ikut ditahan', () => {
    const [unit] = units(conflict([field('status', 'dod_fulfilled'), field('dod_fulfilled')]));
    expect(trigger(unit).field).toBe('dod_fulfilled');
  });
});
