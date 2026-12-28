import { PERM, type Permission } from '../auth/permissions';

export type UsageStep = { key: string; label: string; to: string; hint: string; permission: Permission };

/**
 * Langkah pemakaian aplikasi, urut dari penyiapan data sampai pencatatan (DIG-215, temuan UAT).
 * Disaring dengan `allowed()`, jadi setiap peran hanya melihat langkah yang bisa ia kerjakan.
 */
export const USAGE_STEPS: readonly UsageStep[] = [
  { key: 'master', label: 'Lengkapi master data', to: '/data/proyek', hint: 'Isi proyek dan anggota, lalu periksa peran, kompleksitas, dan hari libur.', permission: PERM.masterDataWrite },
  { key: 'impor', label: 'Impor Project Plan', to: '/data/impor', hint: 'Unggah berkas setiap proyek, lalu jalankan ETL.', permission: PERM.importRun },
  { key: 'alias', label: 'Petakan identitas', to: '/data/alias', hint: 'Hubungkan akun Trello, email commit, dan nama PIC ke anggota.', permission: PERM.masterDataWrite },
  { key: 'timeline', label: 'Lihat kondisi proyek', to: '/digital-twin/timeline', hint: 'Baca kartu ringkasan, lalu cari task yang terlambat di Timeline.', permission: PERM.baselineRead },
  { key: 'dependency', label: 'Telusuri dampaknya', to: '/digital-twin/dependency', hint: 'Pilih task yang terlambat untuk melihat task lain yang ikut tertunda.', permission: PERM.baselineRead },
  { key: 'resource', label: 'Periksa beban anggota', to: '/digital-twin/resource', hint: 'Cari anggota yang bebannya melebihi kapasitas.', permission: PERM.baselineRead },
  { key: 'perubahan', label: 'Catat perubahan', to: '/data/perubahan', hint: 'Catat change request, blocker, atau perubahan prioritas beserta keputusannya.', permission: PERM.changeEventWrite },
  { key: 'ketersediaan', label: 'Catat ketidakhadiran', to: '/data/ketersediaan', hint: 'Catat anggota yang tidak hadir, lalu alihkan task-nya.', permission: PERM.availabilityWrite },
  { key: 'kualitas', label: 'Periksa kualitas data', to: '/data/kualitas', hint: 'Lihat baris impor yang ditolak beserta alasannya.', permission: PERM.dataQualityRead },
  { key: 'task-saya', label: 'Perbarui task saya', to: '/data/task-saya', hint: 'Lihat task yang ditugaskan kepadamu, lalu tandai bila terhambat atau melewati rencana.', permission: PERM.changeEventWriteOwn },
];
