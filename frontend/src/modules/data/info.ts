import type { FeatureInfoText } from '../../shared/components/FeatureInfo';

/** Penjelasan tiap tab Data, kunci sama dengan `dataViews` (DIG-240). */
export const DATA_INFO: Record<string, FeatureInfoText> = {
  proyek: {
    purpose: 'Daftar proyek aplikasi yang dikelola PuTI beserta prioritas, status, dan target peluncurannya.',
    source: 'D-01 projects, diisi lewat form di tab ini.',
    howTo: 'Prioritas 1 adalah yang tertinggi dan tidak boleh sama di antara proyek aktif (planning, development, testing).',
    relation: 'Menjadi induk task, Timeline, Dependency, dan kartu ringkasan Digital Twin.',
  },
  anggota: {
    purpose: 'Daftar anggota tim, peran utama, peran rangkap, dan senioritasnya.',
    source: 'D-02 resources, diisi lewat form di tab ini.',
    howTo: 'Anggota yang bergabung paling lama 90 hari ditandai masa onboarding.',
    relation: 'Peran utama menentukan kapasitas di heatmap. Masa onboarding menurunkan kapasitas itu.',
  },
  peran: {
    purpose: 'Daftar peran dan kapasitas acuannya.',
    source: 'D-03 roles, nilai awal dari dataset dosen pembimbing.',
    howTo: 'Kapasitas acuan adalah total bobot beban yang wajar ditanggung satu anggota dalam satu minggu penuh.',
    relation: 'Kapasitas acuan menjadi penyebut Resource Load Index (RLI) di heatmap.',
  },
  task: {
    purpose: 'Backlog task (PBI) per fitur: prioritas, kompleksitas, story point, estimasi, dan status.',
    source: 'D-05 tasks. Story point disimpan terpisah di tabel internal task_story_point.',
    howTo: 'Kompleksitas menentukan bobot beban. Story point adalah ukuran relatif untuk perencanaan. Estimasi adalah mandays. Tanda "di luar rentang" berarti estimasi tidak sesuai rentang hari level kompleksitasnya.',
    relation: 'Kompleksitas dipakai heatmap, estimasi dipakai jalur kritis di Dependency, dan jadwalnya tampil di Timeline. Story point tidak mengubah keduanya.',
  },
  beban: {
    purpose: 'Tiket dan pekerjaan operasional yang menyita waktu anggota di luar task proyek.',
    source: 'D-08 workload_items, dari form atau impor CSV.',
    howTo: 'Item dihitung sejak mulai dikerjakan sampai selesai. Hotfix dan tiket dengan severity lebih tinggi berbobot lebih besar.',
    relation: 'Masuk sebagai beban non-proyek di heatmap.',
  },
  perubahan: {
    purpose: 'Catatan change request, perubahan prioritas, blocker, overrun, dan hotfix beserta keputusannya.',
    source: 'D-10 change_events, dari form di tab ini dan dari tab Task saya.',
    howTo: 'Urut dari yang terbaru. Keputusan tertentu langsung mengubah status atau prioritas task yang terdampak.',
    relation: 'Muncul sebagai penanda di Timeline.',
  },
  kompleksitas: {
    purpose: 'Master level kompleksitas: rentang hari dan bobot beban, dibandingkan dengan mandays task yang sebenarnya.',
    source: 'D-04 complexity_levels untuk master, D-05 tasks untuk mandays estimasi dan aktual.',
    howTo: 'Rata-rata estimasi atau aktual di luar rentang berarti nilai master atau penetapan level task perlu ditinjau.',
    relation: 'Bobot beban dipakai heatmap untuk setiap task dengan level tersebut.',
  },
  ketersediaan: {
    purpose: 'Kalender cuti, izin mendadak, dan rotasi anggota.',
    source: 'D-09 availability, dibaca bersama hari libur D-11.',
    howTo: 'Hari kerja yang hilang tidak menghitung akhir pekan dan hari libur. Rotasi masuk berarti anggota hadir.',
    relation: 'Mengurangi hari tersedia dan kapasitas di heatmap. Task yang terdampak bisa dialihkan dari tab ini.',
  },
  libur: {
    purpose: 'Tanggal merah dan cuti bersama yang tidak dihitung sebagai hari kerja.',
    source: 'D-11 holidays, diambil dari Google Calendar atau diisi manual.',
    howTo: 'Hasil dari Google Calendar ditinjau dulu sebelum disimpan. Perayaan seperti Malam Tahun Baru bukan hari libur, jadi tidak dipilih otomatis.',
    relation: 'Dipakai semua hitungan hari kerja: durasi cuti, keterlambatan di Timeline dan Dependency, serta kapasitas di heatmap.',
  },
  alias: {
    purpose: 'Pemetaan akun Trello, email commit, dan nama PIC ke anggota tim.',
    source: 'Tabel internal resource_alias.',
    howTo: 'Identitas yang belum dipetakan perlu dihubungkan ke anggota supaya pelakunya dikenali.',
    relation: 'Dipakai saat impor untuk menentukan siapa pelaksana task.',
  },
  impor: {
    purpose: 'Unggah Project Plan untuk menambahkan task ke proyek.',
    source: 'Berkas CSV (UTF-8) atau XLSX dari tim.',
    howTo: 'Periksa pratinjau dan pemetaan kolom sebelum menyimpan. Data masuk ke staging lebih dulu, belum langsung ke backlog.',
    relation: 'Hasil pemeriksaannya tampil di tab Kualitas data.',
  },
  kualitas: {
    purpose: 'Hasil pemeriksaan data impor dan alasan baris ditolak.',
    source: 'Impor terakhir tiap sumber, diperiksa terhadap aturan Data Dictionary.',
    howTo: 'Aturan dikelompokkan menurut karakteristik ISO/IEC 25012. Baris yang ditolak tidak masuk ke tabel final.',
    relation: 'Menjaga data yang dipakai Digital Twin dan tWinner.',
  },
  trello: {
    purpose: 'Arti setiap list Trello sebagai status dan phase task.',
    source: 'Tabel internal trello_list_mapping.',
    howTo: 'Tentukan status dan phase untuk setiap list yang belum dipetakan.',
    relation: 'Dipakai membentuk event log yang tampil di Process Map.',
  },
  konflik: {
    purpose: 'Kolom task yang diubah dari aplikasi tetapi berbeda dengan impor Project Plan terakhir.',
    source: 'Laporan ETL impor Project Plan dan tabel internal task_manual_change.',
    howTo: 'Pertahankan nilai aplikasi atau ambil nilai impor. Status dan tanggal aktual dikonfirmasi bersama.',
    relation: 'Keputusan tercatat di audit log. Nilai yang dipertahankan tidak ditimpa impor berikutnya selama Project Plan belum berubah.',
  },
  'task-saya': {
    purpose: 'Task yang sedang ditugaskan kepada kamu.',
    source: 'D-05 tasks dan D-07 assignments sesuai akun yang login.',
    howTo: 'Tandai task yang terhambat atau melewati rencana, lalu tutup tandanya setelah selesai ditangani.',
    relation: 'Tanda yang dibuat masuk ke Riwayat perubahan.',
  },
};
