import type { DependencyNode } from './api';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];

/** "2026-03-02" menjadi "2 Mar", atau "2 Mar 2027" bila tahunnya berbeda dari `year`. */
export function dayLabel(iso: string, year: string): string {
  const [y, month, day] = iso.split('-');
  return `${Number(day)} ${MONTHS[Number(month) - 1]}${y === year ? '' : ` ${y}`}`;
}

export function planLabel(node: Pick<DependencyNode, 'planned_start' | 'planned_finish'>, year: string): string {
  return `${dayLabel(node.planned_start, year)} – ${dayLabel(node.planned_finish, year)}`;
}

/** Pelaksanaan sebenarnya: belum mulai, sudah mulai, atau mulai sampai selesai. */
export function actualLabel(node: Pick<DependencyNode, 'actual_start' | 'actual_finish'>, year: string): string {
  if (!node.actual_start) return 'belum mulai';
  if (!node.actual_finish) return `mulai ${dayLabel(node.actual_start, year)}`;
  return `${dayLabel(node.actual_start, year)} – ${dayLabel(node.actual_finish, year)}`;
}

/** Nama pelaksana pertama ditambah jumlah sisanya, supaya muat di kotak. */
export function peopleLabel(assignees: string[]): string {
  if (assignees.length === 0) return 'Belum ada pelaksana';
  return assignees.length === 1 ? assignees[0] : `${assignees[0]} +${assignees.length - 1}`;
}
