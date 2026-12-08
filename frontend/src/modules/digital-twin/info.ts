import type { FeatureInfoText } from '../../shared/components/FeatureInfo';

/** Penjelasan tiap tab Digital Twin (DIG-240). */
export const TWIN_INFO: Record<'timeline' | 'resource' | 'dependency' | 'process', FeatureInfoText> = {
  timeline: {
    purpose: 'Gantt yang membandingkan jadwal rencana dan pelaksanaan setiap task.',
    source: 'D-05 tasks, D-10 change_events, dan D-11 holidays.',
    howTo: 'Task yang melewati rencana selesai ditandai terlambat dalam hari kerja. Penanda menunjukkan kejadian perubahan dan hari libur.',
    relation: 'Jadwal yang sama dipakai di Dependency untuk melihat dampak keterlambatan.',
  },
  resource: {
    purpose: 'Heatmap beban kerja anggota per minggu, untuk melihat siapa yang kelebihan beban.',
    source: 'Task dan bobot kompleksitas (D-04, D-05, D-07), beban non-proyek (D-08), kapasitas peran (D-03), cuti (D-09), dan libur (D-11).',
    howTo: 'RLI = beban dibagi kapasitas. Di atas 1,00 berarti overload. Klik satu sel untuk melihat task, cuti, dan libur yang membentuk angkanya, beserta pembanding mandays.',
    relation: 'Bobot diatur di Data > Kompleksitas, kapasitas di Data > Peran, dan cuti di Data > Ketersediaan.',
  },
  dependency: {
    purpose: 'Diagram jaringan urutan task: mana yang harus selesai dulu dan mana yang menentukan selesainya proyek.',
    source: 'D-06 task_dependencies, estimasi dan jadwal D-05, serta pelaksana aktif D-07.',
    howTo: 'Baca dari kiri ke kanan. Setiap kotak memuat jadwal, pelaksana, status, dan kompleksitas. Garis tebal adalah jalur kritis. Klik task untuk melihat dampak bila terlambat.',
    relation: 'Durasi memakai estimasi mandays di backlog. Keterlambatannya dihitung sama seperti di Timeline.',
  },
  process: {
    purpose: 'Peta alur kerja yang benar-benar terjadi, dari riwayat aktivitas task.',
    source: 'Tabel internal event_log.',
    howTo: 'Panah makin tebal berarti urutan itu makin sering terjadi. Geser filter frekuensi untuk menyembunyikan alur yang jarang.',
    relation: 'Bergantung pada pemetaan list di Data > Pemetaan Trello.',
  },
};
