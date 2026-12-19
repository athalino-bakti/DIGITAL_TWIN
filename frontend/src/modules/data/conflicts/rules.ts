import { formatLong } from '../availability/dates';
import type { ConflictField, TaskConflict } from './api';

/** Sama dengan STATUS_GROUP di backend: dikonfirmasi bersama. */
export const STATUS_GROUP: readonly string[] = ['status', 'actual_start', 'actual_finish', 'dod_fulfilled'];

export const FIELD_LABEL: Record<string, string> = {
  status: 'Status',
  priority_rank: 'Prioritas',
  actual_start: 'Mulai aktual',
  actual_finish: 'Selesai aktual',
  dod_fulfilled: 'DoD terpenuhi',
  complexity_id: 'Kompleksitas',
};

export const SOURCE_LABEL: Record<string, string> = {
  status_update: 'ubah status',
  change_event: 'change request',
  blocker: 'blocker',
  planning: 'perencanaan backlog',
};

const DATE_FIELDS = new Set(['actual_start', 'actual_finish']);

/**
 * Nilai teks kontrak menjadi teks yang dibaca pengguna. Label status diberikan pemanggil, supaya
 * modul ini tidak memuat klien HTTP dan bisa dites tanpa browser.
 */
export function showValue(field: string, value: string | null, statusLabel: Record<string, string>): string {
  if (value === null || value === '') return '–';
  if (field === 'status') return statusLabel[value] ?? value;
  if (field === 'dod_fulfilled') return value === 'true' ? 'Ya' : 'Tidak';
  if (DATE_FIELDS.has(field)) return formatLong(value);
  return value;
}

export type ConflictUnit = {
  /** Kolom yang dikirim ke server; kelompok status cukup salah satu kolomnya. */
  key: string;
  label: string;
  fields: ConflictField[];
};

/** Kolom satu task dikelompokkan menjadi unit konfirmasi: kelompok status, lalu kolom lain. */
export function units(conflict: TaskConflict): ConflictUnit[] {
  const group = conflict.fields.filter((f) => STATUS_GROUP.includes(f.field));
  const others = conflict.fields.filter((f) => !STATUS_GROUP.includes(f.field));
  return [
    ...(group.length ? [{ key: group[0].field, label: 'Status dan tanggal aktual', fields: group }] : []),
    ...others.map((f) => ({ key: f.field, label: FIELD_LABEL[f.field] ?? f.field, fields: [f] })),
  ];
}

/** Siapa dan lewat jalur apa nilai aplikasi diubah, dari kolom pemicu konflik. */
export function trigger(unit: ConflictUnit): ConflictField {
  return unit.fields.find((f) => f.held_with === null) ?? unit.fields[0];
}
