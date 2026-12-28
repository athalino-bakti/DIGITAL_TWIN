import { PERM, type Permission } from '../../shared/auth/permissions';

/** Kelompok tab Data menurut urutan kerja (DIG-215). Label dan alamat tab tidak bergantung pada kelompoknya. */
export const DATA_GROUPS = [
  { key: 'master', label: 'Master data' },
  { key: 'impor', label: 'Impor dan pemeriksaan' },
  { key: 'kerja', label: 'Task dan pencatatan' },
] as const;

export type DataGroup = (typeof DATA_GROUPS)[number]['key'];
export type DataView = { key: string; label: string; group: DataGroup; permission: Permission };

// Izin baca tiap tab mengikuti izin endpoint GET-nya di backend (DIG-226).
export const dataViews: readonly DataView[] = [
  { key: 'proyek', label: 'Proyek', group: 'master', permission: PERM.masterDataRead },
  { key: 'anggota', label: 'Anggota', group: 'master', permission: PERM.masterDataRead },
  { key: 'peran', label: 'Peran', group: 'master', permission: PERM.masterDataRead },
  { key: 'kompleksitas', label: 'Kompleksitas', group: 'master', permission: PERM.masterDataRead },
  { key: 'libur', label: 'Hari libur', group: 'master', permission: PERM.masterDataRead },
  { key: 'impor', label: 'Impor dataset', group: 'impor', permission: PERM.importRun },
  { key: 'alias', label: 'Alias identitas', group: 'impor', permission: PERM.masterDataWrite },
  { key: 'trello', label: 'Pemetaan Trello', group: 'impor', permission: PERM.importRun },
  { key: 'kualitas', label: 'Kualitas data', group: 'impor', permission: PERM.dataQualityRead },
  { key: 'konflik', label: 'Konflik impor', group: 'impor', permission: PERM.masterDataWrite },
  { key: 'task', label: 'Task', group: 'kerja', permission: PERM.masterDataRead },
  { key: 'perubahan', label: 'Riwayat perubahan', group: 'kerja', permission: PERM.workloadReadAll },
  { key: 'ketersediaan', label: 'Ketersediaan', group: 'kerja', permission: PERM.workloadReadAll },
  { key: 'beban', label: 'Beban non-proyek', group: 'kerja', permission: PERM.workloadReadAll },
  { key: 'task-saya', label: 'Task saya', group: 'kerja', permission: PERM.workloadReadOwn },
];

/** Tab yang boleh dibuka, per kelompok. Kelompok tanpa tab tidak ditampilkan. */
export function groupViews(views: readonly DataView[]): { key: DataGroup; label: string; views: DataView[] }[] {
  return DATA_GROUPS
    .map((group) => ({ ...group, views: views.filter((view) => view.group === group.key) }))
    .filter((group) => group.views.length > 0);
}
