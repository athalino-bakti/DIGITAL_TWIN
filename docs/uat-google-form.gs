/**
 * Membuat Google Form UAT aplikasi Digital Twin PuTI: modul J&C dan modul tWinner.
 * Sumber: docs/UAT.md (UAT-01 s.d. UAT-22), docs/SUS.md, dan layar Simulasi, Evaluasi,
 * Rekomendasi, dan Laporan (UAT-23 s.d. UAT-33).
 *
 * Cara menjalankan:
 *   1. Buka https://script.new dengan akun Google yang akan memiliki form.
 *   2. Ganti isi editor dengan berkas ini, lalu isi KONFIGURASI.
 *   3. Jalankan buatFormUat dan beri izin. Tautannya muncul di log eksekusi.
 *
 * Setiap kali dijalankan, skrip membuat form dan spreadsheet jawaban baru.
 */

const KONFIGURASI = {
  alamatAplikasi: '', // Alamat staging untuk peserta, misalnya 'https://staging.example'
  versiAplikasi: '',  // Commit atau rilis yang diuji
  fasilitator: '',    // Nama atau kontak fasilitator
};

const JUDUL = 'User Acceptance Test (UAT) Aplikasi Digital Twin PuTI';

const SKENARIO = {
  // ---------- Modul J&C: Data dan Digital Twin ----------
  'UAT-01': {
    judul: 'Masuk dan keluar aplikasi',
    langkah: [
      'Buka halaman login.',
      'Masukkan username Anda dengan password yang salah.',
      'Masukkan password yang benar, lalu klik "Masuk".',
      'Klik "Keluar".',
    ],
    harapan: [
      'Password salah ditolak dengan pesan umum yang tidak menyebut isian mana yang salah.',
      'Password benar membuka halaman awal sesuai peran Anda.',
      'Setelah keluar, halaman data tidak bisa dibuka tanpa login ulang.',
    ],
  },
  'UAT-02': {
    judul: 'Mengelola data proyek',
    langkah: [
      'Buka menu "Data", tab "Proyek".',
      'Klik "Tambah proyek" dan tambahkan satu proyek baru.',
      'Ubah tanggal selesai rencananya.',
      'Cari proyek tersebut di daftar.',
      'Coba simpan tanggal selesai yang lebih awal dari tanggal mulai.',
    ],
    harapan: [
      'Proyek tersimpan dengan ID otomatis.',
      'Perubahan tanggal tampil di daftar.',
      'Tanggal yang tidak valid ditolak dengan pesan di dekat isiannya.',
    ],
  },
  'UAT-03A': {
    judul: 'Mengelola anggota, peran, dan hari libur',
    langkah: [
      'Buka menu "Data", tab "Anggota", lalu tambahkan satu anggota.',
      'Tab "Peran": lihat daftar peran.',
      'Tab "Hari libur": klik "Tambah manual" dan tambahkan satu tanggal libur. Sampaikan tanggalnya kepada fasilitator.',
    ],
    harapan: ['Anggota dan hari libur tersimpan dan tampil di daftar.'],
  },
  'UAT-03B': {
    judul: 'Memeriksa hari libur baru di kalender ketersediaan',
    langkah: [
      'Tanyakan kepada fasilitator tanggal libur yang ditambahkan dengan akun uat_admdata.',
      'Buka menu "Data", tab "Ketersediaan", lalu pindah ke bulan tanggal libur tersebut.',
    ],
    harapan: ['Hari libur baru ditandai di kalender ketersediaan.'],
  },
  'UAT-04': {
    judul: 'Mengimpor Project Plan',
    langkah: [
      'Buka menu "Data", tab "Impor dataset", bagian "Impor Project Plan".',
      'Pilih berkas project_plan_PRJ-001.csv dari fasilitator.',
      'Periksa "Pemetaan kolom" yang terisi otomatis.',
      'Jalankan impor.',
      'Buka tab "Task".',
    ],
    harapan: [
      'Proyek terbaca dari nama berkas.',
      'Kolom berbahasa Indonesia terpetakan otomatis.',
      'Ringkasan impor menampilkan jumlah baris.',
      'Task proyek tersebut muncul di tab "Task".',
    ],
  },
  'UAT-05A': {
    judul: 'Mengimpor berkas kotor dan melihat baris yang ditolak',
    langkah: [
      'Impor berkas Project Plan kotor dari fasilitator.',
      'Buka tab "Kualitas data".',
      'Pilih satu aturan, lalu klik "Lihat baris".',
      'Buka CSV baris ditolak lewat tautan atau berkas dari fasilitator.',
    ],
    harapan: [
      'Laporan menampilkan jumlah baris yang diperiksa, ditolak, dan diberi peringatan.',
      'Setiap baris ditolak menyebut aturan, karakteristik kualitas data, dan alasannya.',
      'CSV berisi baris yang sama dengan di layar.',
    ],
  },
  'UAT-05B': {
    judul: 'Melihat baris yang ditolak',
    langkah: [
      'Tunggu sampai berkas Project Plan kotor selesai diimpor dengan akun uat_admdata.',
      'Buka menu "Data", tab "Kualitas data".',
      'Pilih satu aturan, lalu klik "Lihat baris".',
      'Buka CSV baris ditolak lewat tautan atau berkas dari fasilitator.',
    ],
    harapan: [
      'Laporan menampilkan jumlah baris yang diperiksa, ditolak, dan diberi peringatan.',
      'Setiap baris ditolak menyebut aturan, karakteristik kualitas data, dan alasannya.',
      'CSV berisi baris yang sama dengan di layar.',
    ],
  },
  'UAT-06': {
    judul: 'Memetakan identitas anggota antar tool',
    langkah: [
      'Buka menu "Data", tab "Alias identitas".',
      'Filter sumber Trello, lalu pilih satu identitas di bagian "Belum terpetakan".',
      'Pilih anggota yang sesuai, lalu klik "Petakan".',
    ],
    harapan: [
      'Identitas berpindah ke bagian "Sudah terpetakan" dan jumlah yang belum terpetakan berkurang satu.',
      'Identitas dari riwayat commit tampil dengan alamat surel tersamar, misalnya s***@devti.example.',
    ],
  },
  'UAT-07': {
    judul: 'Memetakan list Trello dan membentuk event log',
    langkah: [
      'Buka menu "Data", tab "Pemetaan Trello", lalu centang "Hanya yang belum dipetakan".',
      'Pada list "QA", pilih Status task "Dalam QA" (Phase boleh diisi "Pengujian"), lalu simpan.',
      'Klik "Bentuk ulang event log".',
    ],
    harapan: [
      'Pemetaan tersimpan.',
      'Event log terbentuk ulang tanpa pesan galat.',
      'Fasilitator memastikan aktivitas "QA" di Process Map berganti menjadi status yang dipetakan. Aktivitas mengikuti Status task; Phase tidak menambah aktivitas.',
    ],
  },
  'UAT-08': {
    judul: 'Mengimpor beban non-proyek',
    langkah: [
      'Buka menu "Data", tab "Beban non-proyek".',
      'Impor CSV beban non-proyek dari fasilitator.',
      'Klik "Tambah item" dan tambahkan satu beban secara manual.',
    ],
    harapan: [
      'Baris yang lolos tersimpan. Baris yang tidak lolos dilaporkan beserta alasannya.',
      'Beban manual tampil di daftar.',
    ],
  },
  'UAT-09': {
    judul: 'Mencatat change request',
    langkah: [
      'Buka menu "Data", tab "Riwayat perubahan", lalu klik "Catat perubahan".',
      'Pilih jenis "Change request", proyek, dan isi ID task terdampak.',
      'Isi peminta dan keputusan. Pilih mode resolusi "Perpanjang durasi", isi tambahan harinya, lalu simpan.',
      'Buka riwayat satu task untuk task tersebut.',
      'Buka menu "Digital Twin", tab "Timeline", lalu cari task tersebut.',
    ],
    harapan: [
      'Kejadian tersimpan dan tampil di riwayat dengan keputusan dan peminta.',
      'Riwayat task memuat kejadian tersebut.',
      'Timeline menandai task dengan penanda "CR / prioritas".',
    ],
  },
  'UAT-10': {
    judul: 'Mencatat hambatan dan overrun pada task sendiri',
    langkah: [
      'Buka menu "Data", tab "Task saya".',
      'Pada satu task berstatus Dikerjakan atau Dalam QA, pilih "Tandai terhambat" dan isi tanggalnya.',
      'Pilih "Hambatan selesai".',
      'Pada task yang lewat rencana, pilih "Catat overrun".',
    ],
    harapan: [
      'Hanya task milik akun ini yang tampil.',
      'Hambatan dan overrun tercatat dengan tanggal yang diisi dan langsung terlihat di daftar.',
    ],
  },
  'UAT-11': {
    judul: 'Mencatat ketidakhadiran mendadak dan mengalihkan task',
    langkah: [
      'Buka menu "Data", tab "Ketersediaan", lalu klik "Catat ketidakhadiran".',
      'Pilih anggota dan isi tanggalnya. Biarkan "Sudah diketahui saat sprint planning" tidak dicentang.',
      'Simpan, lalu pilih "Alihkan" pada satu task terdampak.',
      'Pilih pengganti dari kandidat dan tanggal pengalihan, lalu klik "Alihkan task".',
    ],
    harapan: [
      'Formulir tidak meminta alasan ketidakhadiran.',
      'Ketidakhadiran tampil sebagai "Mendadak".',
      'Daftar task terdampak muncul dan kandidat pengganti tersedia.',
      'Setelah dialihkan, penugasan lama ditutup per tanggal pengalihan.',
    ],
  },
  'UAT-12': {
    judul: 'Memperbarui status task',
    langkah: [
      'Buka menu "Data", tab "Task", lalu pilih satu task berstatus "Dikerjakan".',
      'Ubah statusnya menjadi "Selesai" dan isi tanggal selesai aktual lewat tombol "Tanggal".',
    ],
    harapan: [
      'Status dan tanggal aktual tersimpan.',
      'Fasilitator memastikan bar aktual task di Timeline berhenti di tanggal tersebut.',
    ],
  },
  'UAT-13': {
    judul: 'Melihat ringkasan seluruh proyek aktif',
    langkah: [
      'Buka menu "Digital Twin".',
      'Baca kartu ringkasan.',
      'Bandingkan angka overload dengan tab "Beban Resource".',
    ],
    harapan: [
      'Kartu menampilkan jumlah proyek aktif, proyek lewat target, resource overload, dan resource multi-role.',
      'Angka overload cocok dengan tab "Beban Resource".',
    ],
  },
  'UAT-14': {
    judul: 'Menemukan task yang melewati jadwal rencana',
    langkah: [
      'Buka menu "Digital Twin", tab "Timeline", lalu pilih satu proyek.',
      'Aktifkan "Terlambat saja".',
      'Arahkan kursor ke satu bar.',
      'Lakukan tanpa membuka Project Plan.',
    ],
    harapan: [
      'Gantt menampilkan bar rencana dan aktual per task dan per fase.',
      'Filter menyisakan task yang lewat rencana.',
      'Penanda blocker, overrun, CR, hotfix, dan hari libur tampil di bar terkait.',
    ],
  },
  'UAT-15': {
    judul: 'Menelusuri dampak keterlambatan',
    langkah: [
      'Buka menu "Digital Twin", tab "Dependency", lalu pilih proyek yang sama dengan UAT-14.',
      'Pilih task terlambat yang Anda temukan di UAT-14.',
      'Isi "Keterlambatan yang dirambatkan (hari kerja)" dengan 3.',
      'Lakukan tanpa membuka Project Plan.',
    ],
    harapan: [
      'Network diagram membedakan dependency hard dan soft serta menandai jalur kritis.',
      'Task yang terdampak task terpilih tersorot.',
      'Estimasi dampak menunjukkan pergeseran tanggal selesai.',
    ],
  },
  'UAT-16': {
    judul: 'Melihat alur kerja aktual',
    langkah: [
      'Buka menu "Digital Twin", tab "Process Map", lalu pilih proyek dan rentang tanggal.',
      'Geser slider frekuensi.',
      'Klik satu aktivitas.',
    ],
    harapan: [
      'Graf proses tampil dengan frekuensi dan durasi antar aktivitas.',
      'Slider menyembunyikan jalur yang jarang terjadi.',
      'Klik aktivitas menyorot jalur masuk dan keluarnya.',
    ],
  },
  'UAT-17': {
    judul: 'Mengekspor event log',
    langkah: [
      'Unduh event log (berkas XES) lewat tautan dari fasilitator.',
      'Buka berkasnya di pm4py, ProM, atau Disco.',
    ],
    harapan: [
      'Berkas terbuka tanpa galat.',
      'Setiap event memiliki concept:name, time:timestamp, dan org:resource.',
      'Jumlah case sama dengan yang tampil di Process Map.',
    ],
  },
  'UAT-18': {
    judul: 'Menemukan anggota yang overload',
    langkah: [
      'Buka menu "Digital Twin", tab "Beban Resource".',
      'Pilih filter proyek atau peran.',
      'Aktifkan "Overload saja".',
      'Klik satu sel.',
    ],
    harapan: [
      'Heatmap menampilkan Resource Load Index (RLI) per anggota per minggu dengan legenda kategori.',
      'Filter menyisakan anggota yang punya minggu overload.',
      'Rincian sel memuat beban proyek, beban non-proyek, kapasitas, hari tersedia, dan jumlah task aktif.',
    ],
  },
  'UAT-19': {
    judul: 'Menyediakan data final untuk tWinner',
    langkah: [
      'Unduh paket final sources lewat tautan dari fasilitator.',
      'Periksa berkas di dalam paket.',
      'Amati perwakilan tWinner membaca view RLI, lalu mencoba mengubah data, dengan role basis data read-only.',
    ],
    harapan: [
      'Paket berisi 11 CSV (D-01 sampai D-11) dengan kolom sesuai data contract.',
      'Role tWinner bisa membaca tetapi tidak bisa mengubah data.',
    ],
  },
  'UAT-20': {
    judul: 'Memastikan data anggota lain tidak terbuka',
    langkah: [
      'Periksa menu dan tab di halaman "Data" yang tampil.',
      'Buka tab "Task".',
      'Ketik langsung alamat /data/ketersediaan di browser.',
      'Ketik langsung alamat /digital-twin, lalu /simulasi, di browser.',
    ],
    harapan: [
      'Menu "Digital Twin", "Simulasi", "Evaluasi", "Rekomendasi", dan "Laporan" tidak tampil.',
      'Tab "Beban non-proyek", "Riwayat perubahan", "Ketersediaan", "Alias identitas", "Impor dataset", "Kualitas data", dan "Pemetaan Trello" tidak tampil.',
      'Tab "Task" hanya memuat task yang ditugaskan ke akun ini.',
      '/data/ketersediaan dialihkan ke tab "Proyek".',
      '/digital-twin dan /simulasi menampilkan halaman "Tidak punya akses".',
    ],
  },
  'UAT-21': {
    judul: 'Memastikan impor dan ubah master data hanya untuk Admin Data',
    langkah: [
      'Periksa tab di halaman "Data".',
      'Buka tab "Proyek", "Anggota", dan "Task", lalu cari tombol tambah atau ubah.',
    ],
    harapan: [
      'Anda dapat membaca proyek, anggota, dan task.',
      'Tab "Impor dataset", "Alias identitas", dan "Pemetaan Trello" tidak tampil.',
      'Tidak ada tombol untuk menambah atau mengubah master data.',
    ],
  },
  'UAT-22': {
    judul: 'Memeriksa ketersediaan layanan',
    langkah: ['Buka /api/v1/health.', 'Buka /api/v1/health/ready.'],
    harapan: ['Keduanya membalas status 200.', 'Respons "ready" menyatakan basis data terhubung.'],
  },

  // ---------- Modul tWinner: Simulasi ----------
  'UAT-23': {
    judul: 'Simulasi: membuat skenario what-if',
    langkah: [
      'Buka menu "Simulasi", lalu pilih "Buat skenario baru".',
      'Pilih situasi "Task Overrun".',
      'Ganti nama skenario dengan kode peserta Anda, misalnya "P01 Overrun A".',
      'Klik "Simpan Skenario" sebelum mengisi parameter lain.',
      'Pilih proyek, feature, dan task. Isi "Estimasi baru (hari)" lebih besar dari estimasi awal. Isi "Sisa pekerjaan (hari)" paling banyak sebesar estimasi baru; untuk task yang belum mulai, isi sama dengan estimasi baru.',
      'Klik "Simpan Skenario" lagi.',
    ],
    harapan: [
      'Delapan situasi keputusan tersedia untuk dipilih.',
      'Skenario yang belum lengkap tidak bisa disimpan, dan pesannya muncul di isian terkait.',
      '"Estimasi awal (hari)" terisi otomatis dari data task.',
      'Setelah lengkap, skenario berstatus "Tersimpan".',
    ],
  },
  'UAT-24': {
    judul: 'Simulasi: menjalankan simulasi tanpa menyimpan',
    langkah: [
      'Pada skenario dari UAT-23, klik "Jalankan Simulasi".',
      'Pilih mode "Run Only", lalu jalankan.',
      'Baca bagian "Ringkasan KPI".',
      'Buka menu "Evaluasi" dan cari skenario Anda.',
    ],
    harapan: [
      'Hasil muncul dengan keterangan "Sementara (tidak tersimpan)".',
      'Ringkasan KPI menampilkan 11 indikator dalam kelompok Jadwal, Beban kerja, dan Efisiensi. Selain RLI yang ditampilkan per anggota, indikator yang tersedia memuat nilai awal dan statusnya.',
      'Di Evaluasi, skenario belum bisa dipilih karena "Belum ada hasil tersimpan".',
    ],
  },
  'UAT-25': {
    judul: 'Simulasi: menjalankan dan menyimpan dengan Monte Carlo',
    langkah: [
      'Buka lagi skenario dari UAT-23 lewat "Skenario tersimpan", lalu klik "Jalankan Simulasi".',
      'Pilih "Run and Save" dan centang "Aktifkan replikasi Monte Carlo".',
      'Isi "Jumlah replikasi" dengan 5 dan perhatikan pesannya, lalu ubah menjadi 100 dan jalankan.',
      'Pindah ke menu lain, lalu buka lagi skenario tersebut.',
    ],
    harapan: [
      'Jumlah replikasi 5 ditolak karena minimum 10.',
      'Hasil berstatus "Tersimpan" dan mencantumkan 100 replikasi beserta seed-nya.',
      'Hasil yang sama tampil kembali saat skenario dibuka ulang.',
    ],
  },
  'UAT-26': {
    judul: 'Simulasi: membaca dampak skenario',
    langkah: [
      'Pada hasil UAT-25, buka tampilan "Jadwal".',
      'Buka tampilan "Beban Anggota", lalu pilih satu anggota.',
      'Buka tampilan "Dampak & Catatan", centang "Hanya terdampak", lalu klik satu proyek.',
      'Tutup rinciannya, lalu pilih "Analisis risiko (Monte Carlo)".',
    ],
    harapan: [
      'Jadwal membandingkan tanggal selesai awal dengan tanggal selesai skenario per task.',
      'Beban Anggota membandingkan beban awal dan beban skenario per minggu.',
      'Dampak & Catatan menampilkan pergeseran hari kerja, jumlah task terdampak, dan status target per proyek.',
      'Analisis risiko menampilkan perkiraan selesai (P50) dan rentang P10–P90.',
    ],
  },
  'UAT-27': {
    judul: 'Simulasi: menduplikasi skenario untuk alternatif',
    langkah: [
      'Pada skenario dari UAT-23, klik "Edit konfigurasi", lalu "Duplikat".',
      'Ganti nama salinannya, misalnya "P01 Overrun B".',
      'Perbesar "Estimasi baru (hari)" dan sesuaikan "Sisa pekerjaan (hari)".',
      'Jalankan dengan "Run and Save". Jangan ubah tanggal mulai simulasi.',
      'Buka "Skenario tersimpan" dan periksa skenario asal.',
    ],
    harapan: [
      'Salinan dibuat dengan parameter yang sama dengan skenario asal.',
      'Perubahan pada salinan tidak mengubah skenario asal.',
      'Kedua skenario tampil di "Skenario tersimpan".',
    ],
  },
  'UAT-28': {
    judul: 'Simulasi: ketidakhadiran anggota dengan pengganti',
    langkah: [
      'Buat skenario baru dengan situasi "Member Absence", lalu beri nama dengan kode peserta Anda.',
      'Pilih anggota yang disebutkan fasilitator dan jenis ketidakhadirannya.',
      'Isi tanggal selesai yang lebih awal dari tanggal mulai, coba simpan, lalu perbaiki dengan periode dari fasilitator.',
      'Centang "Gunakan resolusi" dan pilih "Pengganti selama ketidakhadiran".',
      'Jalankan dengan "Run and Save", lalu buka "Jadwal" dan "Beban Anggota".',
    ],
    harapan: [
      'Periode yang tidak valid ditolak dengan pesan di isiannya.',
      'Anggota yang tidak hadir tidak mengerjakan task selama periode tersebut.',
      'Dampak pada jadwal dan beban pengganti terlihat di hasil.',
    ],
  },

  // ---------- Modul tWinner: Evaluasi ----------
  'UAT-29': {
    judul: 'Evaluasi: membandingkan skenario',
    langkah: [
      'Buka menu "Evaluasi", lalu cari skenario dengan kode peserta Anda.',
      'Pilih skenario dari UAT-25 dan UAT-27, lalu klik "Bandingkan skenario".',
      'Baca "Ringkasan perbandingan" dan "Perbandingan KPI". Buka keterangan satu indikator.',
      'Pada "RLI per anggota", ganti minggunya.',
    ],
    harapan: [
      'Ringkasan menampilkan peringkat skenario serta jumlah KPI yang membaik, tetap, dan memburuk.',
      'Tabel KPI menampilkan kondisi awal dan nilai setiap skenario, dengan status yang mudah dibedakan.',
      'Keterangan indikator menjelaskan arti, rumus, dan toleransinya.',
      'RLI per anggota berubah sesuai minggu yang dipilih.',
    ],
  },

  // ---------- Modul tWinner: Rekomendasi ----------
  'UAT-30': {
    judul: 'Rekomendasi: masalah pada kondisi saat ini',
    langkah: [
      'Buka menu "Rekomendasi", mode "Global (baseline)".',
      'Baca jumlah masalah, proyek terlambat, dan anggota berbeban berlebih.',
      'Pilih satu masalah dan baca fakta serta sarannya.',
      'Bila ada tindakan yang disarankan, klik "Lihat rincian dan dampak KPI".',
    ],
    harapan: [
      'Setiap masalah memuat fakta pendukung, misalnya target, perkiraan selesai, dan penyebab.',
      'Setiap masalah memuat tindakan yang disarankan beserta alasannya, atau penjelasan mengapa tidak ada saran.',
      'Penjelasannya dapat Anda pahami tanpa bantuan fasilitator.',
    ],
  },
  'UAT-31': {
    judul: 'Rekomendasi: alternatif keputusan per skenario',
    langkah: [
      'Pada menu "Rekomendasi", pilih mode "Per skenario".',
      'Pilih skenario dari UAT-25. Bila analisis masih berjalan, tunggu sampai berstatus "Selesai".',
      'Baca hasil rekomendasinya, lalu tabel "Peringkat kandidat".',
      'Klik "Lihat" pada satu kandidat.',
    ],
    harapan: [
      'Kandidat tampil menurut peringkat dengan skor total, dan pilihan Anda ditandai "Pilihan Anda".',
      'Rincian kandidat menampilkan penilaian, alasan, dan dampaknya pada KPI.',
      'Layar menjelaskan bahwa rekomendasi mendukung keputusan, bukan menggantikannya.',
    ],
  },

  // ---------- Modul tWinner: Laporan ----------
  'UAT-32': {
    judul: 'Laporan: mengekspor hasil ke PDF',
    langkah: [
      'Buka menu "Laporan", lalu pilih skenario dari UAT-25.',
      'Baca pratinjau laporan dan bandingkan KPI-nya dengan hasil di menu "Simulasi".',
      'Pilih "Laporan ringkas", lalu klik "Export PDF".',
      'Pilih "Laporan lengkap", lalu klik "Export PDF" lagi.',
      'Buka kedua berkas PDF.',
    ],
    harapan: [
      'Laporan memuat informasi skenario, dampak simulasi, evaluasi KPI, rekomendasi keputusan, dan catatan simulasi.',
      'Angka KPI sama dengan hasil di menu "Simulasi".',
      'Kedua PDF terunduh dan terbaca. Laporan lengkap juga memuat RLI mingguan per anggota.',
    ],
  },
  'UAT-33': {
    judul: 'Penanda hasil yang tidak lagi sesuai',
    langkah: [
      'Buka skenario dari UAT-27 di menu "Simulasi", lalu klik "Edit konfigurasi".',
      'Ubah "Estimasi baru (hari)" dan "Sisa pekerjaan (hari)", lalu klik "Simpan Skenario" tanpa menjalankan simulasi.',
      'Cari skenario tersebut di menu "Evaluasi" dan "Laporan".',
    ],
    harapan: [
      'Simulasi memberi tahu bahwa konfigurasi mungkin berbeda dari hasil yang tampil.',
      'Di Evaluasi, skenario ditandai "Perlu simulasi ulang" dan tidak bisa dipilih.',
      'Di Laporan, skenario ditandai "(perlu simulasi ulang)" dan tidak bisa dipilih.',
    ],
  },
};

const TWINNER = ['UAT-23', 'UAT-24', 'UAT-25', 'UAT-26', 'UAT-27', 'UAT-28', 'UAT-29', 'UAT-30', 'UAT-31', 'UAT-32', 'UAT-33'];

// Peserta hanya melihat skenario sesinya. UAT-03 dan UAT-05 dipecah karena memakai dua akun.
const SESI = [
  { akun: 'uat_kaur', nama: 'Kaur/Asman: Data dan Digital Twin', skenario: ['UAT-01', 'UAT-11', 'UAT-13', 'UAT-18', 'UAT-21'] },
  { akun: 'uat_kaur', nama: 'Kaur/Asman: Simulasi, Evaluasi, Rekomendasi, dan Laporan', skenario: TWINNER },
  { akun: 'uat_sa', nama: 'System Analyst: Data dan Digital Twin', skenario: ['UAT-01', 'UAT-03B', 'UAT-05B', 'UAT-09', 'UAT-14', 'UAT-15', 'UAT-16', 'UAT-17', 'UAT-19', 'UAT-21'] },
  { akun: 'uat_sa', nama: 'System Analyst: Simulasi, Evaluasi, Rekomendasi, dan Laporan', skenario: TWINNER },
  { akun: 'uat_anggota', nama: 'Anggota tim pengembang', skenario: ['UAT-01', 'UAT-10', 'UAT-20'] },
  { akun: 'uat_admdata', nama: 'Admin Data', skenario: ['UAT-01', 'UAT-02', 'UAT-03A', 'UAT-04', 'UAT-05A', 'UAT-06', 'UAT-07', 'UAT-12'] },
  { akun: 'uat_sa_admdata', nama: 'System Analyst merangkap Admin Data', skenario: ['UAT-08'] },
  { akun: 'uat_adminit', nama: 'Admin IT', skenario: ['UAT-22'] }, // Harus terakhir: langsung kirim tanpa SUS.
];

const PILIHAN_HASIL = ['Berhasil', 'Berhasil dengan catatan', 'Gagal', 'Tidak dijalankan'];

// Terjemahan Sharfina & Santoso (2016) dari docs/SUS.md; hanya nama aplikasinya yang disesuaikan.
// Jangan mengubah kalimat atau urutannya: skor tidak lagi sebanding dengan acuan 68.
const SUS = [
  'Saya berpikir akan menggunakan aplikasi Digital Twin PuTI ini lagi.',
  'Saya merasa aplikasi Digital Twin PuTI ini rumit untuk digunakan.',
  'Saya merasa aplikasi Digital Twin PuTI ini mudah digunakan.',
  'Saya membutuhkan bantuan dari orang lain atau teknisi dalam menggunakan aplikasi Digital Twin PuTI ini.',
  'Saya merasa fitur-fitur aplikasi Digital Twin PuTI ini berjalan dengan semestinya.',
  'Saya merasa ada banyak hal yang tidak konsisten (tidak serasi) pada aplikasi Digital Twin PuTI ini.',
  'Saya merasa orang lain akan memahami cara menggunakan aplikasi Digital Twin PuTI ini dengan cepat.',
  'Saya merasa aplikasi Digital Twin PuTI ini membingungkan.',
  'Saya merasa tidak ada hambatan dalam menggunakan aplikasi Digital Twin PuTI ini.',
  'Saya perlu membiasakan diri terlebih dahulu sebelum menggunakan aplikasi Digital Twin PuTI ini.',
];

function buatFormUat() {
  const form = FormApp.create(JUDUL);
  form.setTitle(JUDUL)
    .setDescription(teksPembuka_())
    .setProgressBar(true)
    .setShuffleQuestions(false)
    .setShowLinkToRespondAgain(true)
    .setConfirmationMessage('Terima kasih, hasil Anda sudah tercatat. Bila masih ada sesi lain, isi form ini lagi untuk sesi tersebut.');

  // Halaman 1: peserta
  form.addMultipleChoiceItem()
    .setTitle('Peran Anda di PuTI')
    .setChoiceValues(['Kaur/Asman', 'System Analyst', 'Anggota tim pengembang'])
    .showOtherOption(true)
    .setRequired(true);
  form.addTextItem()
    .setTitle('Kode peserta')
    .setHelpText('Diberikan fasilitator, misalnya P01. Nama tidak perlu ditulis. Pakai kode yang sama setiap kali mengisi form ini.')
    .setRequired(true);
  const pilihanSesi = form.addMultipleChoiceItem()
    .setTitle('Sesi UAT mana yang Anda jalankan sekarang?')
    .setHelpText('Pilihan ini menentukan skenario yang tampil.')
    .setRequired(true);

  // Satu halaman per skenario
  const awalSesi = SESI.map((sesi) => {
    const halaman = sesi.skenario.map((kunci, i) =>
      tambahSkenario_(form, sesi, kunci, `Skenario ${i + 1} dari ${sesi.skenario.length}`));
    return halaman[0];
  });

  // Halaman penutup
  const penutup = form.addPageBreakItem().setTitle('Sebelum mengirim');
  const sudahSelesai = form.addMultipleChoiceItem()
    .setTitle('Apakah semua sesi yang diberikan kepada Anda sudah selesai?')
    .setHelpText('Kuesioner kemudahan penggunaan diisi satu kali per peserta, setelah sesi terakhir.')
    .setRequired(true);
  const halamanSus = tambahSus_(form);

  // Percabangan. setGoToPage pada page break mengatur tujuan halaman SEBELUMNYA.
  pilihanSesi.setChoices(SESI.map((sesi, i) =>
    pilihanSesi.createChoice(`${sesi.nama} (${sesi.akun})`, awalSesi[i])));
  awalSesi.slice(1).forEach((halaman) => halaman.setGoToPage(penutup));
  penutup.setGoToPage(FormApp.PageNavigationType.SUBMIT); // Hanya dicapai dari sesi terakhir, uat_adminit
  sudahSelesai.setChoices([
    sudahSelesai.createChoice('Sudah, lanjut ke kuesioner kemudahan penggunaan', halamanSus),
    sudahSelesai.createChoice('Belum, kirim dulu dan lanjut ke sesi berikutnya', FormApp.PageNavigationType.SUBMIT),
  ]);

  const lembar = SpreadsheetApp.create(`${JUDUL} (Jawaban)`);
  form.setDestination(FormApp.DestinationType.SPREADSHEET, lembar.getId());

  Logger.log('Bagikan ke peserta: ' + form.getPublishedUrl());
  Logger.log('Ubah form: ' + form.getEditUrl());
  Logger.log('Jawaban: ' + lembar.getUrl());
}

function teksPembuka_() {
  const baris = [
    'Form ini mencatat hasil User Acceptance Test aplikasi Digital Twin PuTI, mencakup modul Data, Digital Twin, Simulasi, Evaluasi, Rekomendasi, dan Laporan.',
    '',
    'Cara mengisi:',
    '1. Pilih sesi yang Anda jalankan. Hanya skenario untuk sesi itu yang tampil.',
    '2. Jalankan sendiri langkah-langkahnya, lalu bandingkan dengan hasil yang diharapkan.',
    '3. Bila kesulitan, minta bantuan fasilitator dan catat bahwa Anda membutuhkan bantuan.',
    '4. Bila mendapat lebih dari satu sesi, isi form ini satu kali untuk setiap sesi.',
    '',
    'Semua data uji bersifat fiktif. Yang diuji adalah aplikasinya, bukan Anda.',
  ];
  if (KONFIGURASI.alamatAplikasi) baris.push('', 'Aplikasi: ' + KONFIGURASI.alamatAplikasi);
  if (KONFIGURASI.versiAplikasi) baris.push('Versi: ' + KONFIGURASI.versiAplikasi);
  if (KONFIGURASI.fasilitator) baris.push('Fasilitator: ' + KONFIGURASI.fasilitator);
  return baris.join('\n');
}

function tambahSkenario_(form, sesi, kunci, posisi) {
  const skenario = SKENARIO[kunci];
  const kode = kunci.slice(0, 6); // UAT-03A -> UAT-03
  const label = `[${sesi.akun}] ${kode}`; // Menjaga judul kolom jawaban tetap unik
  const halaman = form.addPageBreakItem()
    .setTitle(`${kode}: ${skenario.judul}`)
    .setHelpText([
      `${posisi} · Akun: ${sesi.akun}`,
      '',
      'LANGKAH',
      ...skenario.langkah.map((teks, i) => `${i + 1}. ${teks}`),
      '',
      'HASIL YANG DIHARAPKAN',
      ...skenario.harapan.map((teks) => `• ${teks}`),
    ].join('\n'));
  form.addMultipleChoiceItem()
    .setTitle(`${label} Hasil`)
    .setHelpText('Berhasil: semua hasil yang diharapkan muncul. Berhasil dengan catatan: fungsi berjalan, tetapi ada kekurangan kecil, misalnya label membingungkan. Gagal: ada hasil yang tidak muncul atau salah. Tidak dijalankan: skenario tidak dapat dikerjakan.')
    .setChoiceValues(PILIHAN_HASIL)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle(`${label} Apakah Anda membutuhkan bantuan fasilitator?`)
    .setChoiceValues(['Tidak', 'Ya'])
    .setRequired(true);
  form.addParagraphTextItem()
    .setTitle(`${label} Catatan dan temuan`)
    .setHelpText('Mohon diisi bila hasilnya bukan "Berhasil": langkah ke berapa, apa yang Anda harapkan, dan apa yang terjadi. Bila dibantu, tuliskan di bagian mana.');
  return halaman;
}

function tambahSus_(form) {
  const halaman = form.addPageBreakItem()
    .setTitle('Kuesioner kemudahan penggunaan (SUS)')
    .setHelpText('Pilih satu angka untuk setiap pernyataan sesuai pengalaman Anda selama UAT. Isi sebelum berdiskusi dengan peserta lain. Bila ragu, pilih angka 3.');
  SUS.forEach((pernyataan, i) => {
    form.addScaleItem()
      .setTitle(`${i + 1}. ${pernyataan}`)
      .setBounds(1, 5)
      .setLabels('Sangat tidak setuju', 'Sangat setuju')
      .setRequired(true);
  });
  form.addParagraphTextItem()
    .setTitle('Saran (opsional)')
    .setHelpText('Bagian aplikasi mana yang paling menyulitkan atau perlu diperbaiki?');
  return halaman;
}
