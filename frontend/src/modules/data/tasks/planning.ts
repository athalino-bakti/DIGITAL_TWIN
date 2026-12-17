import type { ComplexityLevel } from '../complexity/api';
import type { Task } from './api';

/** Skala story point, sama dengan STORY_POINTS di backend (DIG-239). */
export const STORY_POINTS = [1, 2, 3, 5, 8, 13, 21] as const;

const days = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 });

/** Keterangan bila estimasi task di luar rentang hari level kompleksitasnya, atau null bila sesuai. */
export function rangeWarning(task: Pick<Task, 'estimated_days' | 'complexity_id'>, levels: readonly ComplexityLevel[]): string | null {
  const level = levels.find((item) => item.complexity_id === task.complexity_id);
  if (!level || (task.estimated_days >= level.min_days && task.estimated_days <= level.max_days)) return null;
  return `di luar rentang ${level.complexity_name} (${days.format(level.min_days)}–${days.format(level.max_days)} hari)`;
}

/** Jumlah story point satu kelompok dan berapa task yang belum diisi. */
export function sumPoints(tasks: readonly Pick<Task, 'story_points'>[]): { total: number; missing: number } {
  return {
    total: tasks.reduce((sum, task) => sum + (task.story_points ?? 0), 0),
    missing: tasks.filter((task) => task.story_points === null).length,
  };
}
