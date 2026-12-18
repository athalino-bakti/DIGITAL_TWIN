/**
 * Membuat Google Form UAT khusus modul tWinner: Simulasi, Evaluasi, Rekomendasi, dan Laporan.
 * Kode dan isi skenario (UAT-23 s.d. UAT-33) sama dengan form gabungan di uat-google-form.gs.
 *
 * Cara menjalankan:
 *   1. Buka https://script.new (proyek baru, terpisah dari form gabungan).
 *   2. Ganti isi editor dengan berkas ini, lalu isi KONFIGURASI.
 *   3. Jalankan buatFormUatTwinner dan beri izin. Tautannya muncul di log eksekusi.
 *
 * Setiap kali dijalankan, skrip membuat form dan spreadsheet jawaban baru.
 */

const KONFIGURASI = {
  alamatAplikasi: '', // Alamat staging untuk peserta, misalnya 'https://staging.example'
  versiAplikasi: '',  // Commit atau rilis yang diuji
  fasilitator: '',    // Nama atau kontak fasilitator
};

const JUDUL = 'User Acceptance Test (UAT) tWinner';

const SKENARIO = {
  // ---------- Simulasi ----------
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

  // ---------- Evaluasi ----------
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

  // ---------- Rekomendasi ----------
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

  // ---------- Laporan ----------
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

const PILIHAN_HASIL = ['Berhasil', 'Berhasil dengan catatan', 'Gagal', 'Tidak dijalankan'];

// Terjemahan Sharfina & Santoso (2016) dari docs/SUS.md; hanya nama aplikasinya yang disesuaikan.
// Jangan mengubah kalimat atau urutannya: skor tidak lagi sebanding dengan acuan 68.
const SUS = [
  'Saya berpikir akan menggunakan aplikasi tWinner ini lagi.',
  'Saya merasa aplikasi tWinner ini rumit untuk digunakan.',
  'Saya merasa aplikasi tWinner ini mudah digunakan.',
  'Saya membutuhkan bantuan dari orang lain atau teknisi dalam menggunakan aplikasi tWinner ini.',
  'Saya merasa fitur-fitur aplikasi tWinner ini berjalan dengan semestinya.',
  'Saya merasa ada banyak hal yang tidak konsisten (tidak serasi) pada aplikasi tWinner ini.',
  'Saya merasa orang lain akan memahami cara menggunakan aplikasi tWinner ini dengan cepat.',
  'Saya merasa aplikasi tWinner ini membingungkan.',
  'Saya merasa tidak ada hambatan dalam menggunakan aplikasi tWinner ini.',
  'Saya perlu membiasakan diri terlebih dahulu sebelum menggunakan aplikasi tWinner ini.',
];

function buatFormUatTwinner() {
  const form = FormApp.create(JUDUL);
  form.setTitle(JUDUL)
    .setDescription(teksPembuka_())
    .setProgressBar(true)
    .setShuffleQuestions(false)
    .setConfirmationMessage('Terima kasih, hasil Anda sudah tercatat.');

  form.addMultipleChoiceItem()
    .setTitle('Peran Anda di PuTI')
    .setChoiceValues(['Kaur/Asman', 'System Analyst'])
    .showOtherOption(true)
    .setRequired(true);
  form.addTextItem()
    .setTitle('Kode peserta')
    .setHelpText('Diberikan fasilitator, misalnya P01. Nama tidak perlu ditulis. Pakai kode ini juga saat memberi nama skenario di aplikasi.')
    .setRequired(true);

  const kode = Object.keys(SKENARIO);
  kode.forEach((k, i) => tambahSkenario_(form, k, `Skenario ${i + 1} dari ${kode.length}`));
  tambahSus_(form);

  const lembar = SpreadsheetApp.create(`${JUDUL} (Jawaban)`);
  form.setDestination(FormApp.DestinationType.SPREADSHEET, lembar.getId());

  Logger.log('Bagikan ke peserta: ' + form.getPublishedUrl());
  Logger.log('Ubah form: ' + form.getEditUrl());
  Logger.log('Jawaban: ' + lembar.getUrl());
}

function teksPembuka_() {
  const baris = [
    'Form ini mencatat hasil User Acceptance Test tWinner, yaitu menu Simulasi, Evaluasi, Rekomendasi, dan Laporan pada aplikasi Digital Twin PuTI.',
    '',
    'Cara mengisi:',
    '1. Login dengan akun Kaur/Asman atau System Analyst dari fasilitator.',
    '2. Kerjakan skenario secara berurutan, karena beberapa skenario memakai hasil skenario sebelumnya.',
    '3. Jalankan sendiri langkah-langkahnya, lalu bandingkan dengan hasil yang diharapkan.',
    '4. Bila kesulitan, minta bantuan fasilitator dan catat bahwa Anda membutuhkan bantuan.',
    '5. Isi kuesioner kemudahan penggunaan di halaman terakhir.',
    '',
    'Semua data uji bersifat fiktif. Yang diuji adalah aplikasinya, bukan Anda.',
  ];
  if (KONFIGURASI.alamatAplikasi) baris.push('', 'Aplikasi: ' + KONFIGURASI.alamatAplikasi);
  if (KONFIGURASI.versiAplikasi) baris.push('Versi: ' + KONFIGURASI.versiAplikasi);
  if (KONFIGURASI.fasilitator) baris.push('Fasilitator: ' + KONFIGURASI.fasilitator);
  return baris.join('\n');
}

function tambahSkenario_(form, kode, posisi) {
  const skenario = SKENARIO[kode];
  form.addPageBreakItem()
    .setTitle(`${kode}: ${skenario.judul}`)
    .setHelpText([
      posisi,
      '',
      'LANGKAH',
      ...skenario.langkah.map((teks, i) => `${i + 1}. ${teks}`),
      '',
      'HASIL YANG DIHARAPKAN',
      ...skenario.harapan.map((teks) => `• ${teks}`),
    ].join('\n'));
  form.addMultipleChoiceItem()
    .setTitle(`${kode} Hasil`)
    .setHelpText('Berhasil: semua hasil yang diharapkan muncul. Berhasil dengan catatan: fungsi berjalan, tetapi ada kekurangan kecil, misalnya label membingungkan. Gagal: ada hasil yang tidak muncul atau salah. Tidak dijalankan: skenario tidak dapat dikerjakan.')
    .setChoiceValues(PILIHAN_HASIL)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle(`${kode} Apakah Anda membutuhkan bantuan fasilitator?`)
    .setChoiceValues(['Tidak', 'Ya'])
    .setRequired(true);
  form.addParagraphTextItem()
    .setTitle(`${kode} Catatan dan temuan`)
    .setHelpText('Mohon diisi bila hasilnya bukan "Berhasil": langkah ke berapa, apa yang Anda harapkan, dan apa yang terjadi. Bila dibantu, tuliskan di bagian mana.');
}

function tambahSus_(form) {
  form.addPageBreakItem()
    .setTitle('Kuesioner kemudahan penggunaan (SUS)')
    .setHelpText('"Aplikasi tWinner" berarti menu Simulasi, Evaluasi, Rekomendasi, dan Laporan yang baru Anda coba. Pilih satu angka untuk setiap pernyataan sesuai pengalaman Anda. Isi sebelum berdiskusi dengan peserta lain. Bila ragu, pilih angka 3.');
  SUS.forEach((pernyataan, i) => {
    form.addScaleItem()
      .setTitle(`${i + 1}. ${pernyataan}`)
      .setBounds(1, 5)
      .setLabels('Sangat tidak setuju', 'Sangat setuju')
      .setRequired(true);
  });
  form.addParagraphTextItem()
    .setTitle('Saran (opsional)')
    .setHelpText('Bagian mana yang paling menyulitkan atau perlu diperbaiki?');
}
