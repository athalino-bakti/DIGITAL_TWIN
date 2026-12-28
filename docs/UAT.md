# Skenario UAT (DIG-211)

Dokumen ini memuat skenario User Acceptance Test (UAT) aplikasi J&C yang dijalankan bersama pihak PuTI pada minggu ke-13. Skenario disusun dari kebutuhan fungsional FR-01 sampai FR-14 pada dokumen Hasil Perancangan, dikelompokkan per increment, dan diberi karakteristik kualitas ISO/IEC 25010:2023 yang diuji. Kemudahan penggunaan (interaction capability) tidak diuji per skenario, tetapi diukur dengan kuesioner SUS setelah UAT selesai ([SUS.md](SUS.md)).

## Acuan

| Acuan | Dipakai untuk |
| --- | --- |
| ISO/IEC 25010:2023 | Karakteristik yang diuji: functional suitability (completeness, correctness, appropriateness), security (confidentiality, accountability), compatibility (interoperability) |
| Proposal Bab III.3.3 | Peserta, waktu, dan kriteria penerimaan |
| Hasil Perancangan, Tabel 2 | Kode kebutuhan fungsional FR-01 sampai FR-14 |
| [ACCESS_MATRIX.md](ACCESS_MATRIX.md) | Hak akses tiap peran yang diuji pada skenario pembatasan akses |

## Peserta dan akun

Setiap peserta memakai akun sesuai perannya. Akun dibuat Admin IT di staging sebelum sesi dimulai. Setiap akun memegang satu peran agar hasil pengujian akses tidak tercampur, kecuali `uat_sa_admdata` yang meniru System Analyst PuTI yang merangkap Admin Data.

| Akun | Peran aplikasi | Dijalankan oleh | Keterangan |
| --- | --- | --- | --- |
| `uat_kaur` | `kaur_asman` | Kaur/Asman PuTI | |
| `uat_sa` | `system_analyst` | System Analyst PuTI | |
| `uat_anggota` | `anggota_tim` | Anggota tim pengembang | Ditautkan ke anggota yang punya task Dikerjakan dan task lewat rencana (UAT-10): isi `--resource-id` dengan ID yang dicetak `synthetic.load --uat` (Persiapan langkah 2), atau anggota lain yang punya task Dikerjakan atau Dalam QA yang sudah lewat rencana |
| `uat_admdata` | `admin_data` | System Analyst PuTI | Peran Admin Data saja, untuk menguji fungsi pengelolaan data |
| `uat_sa_admdata` | `system_analyst` dan `admin_data` | System Analyst PuTI | Gabungan seperti di PuTI, karena SA merangkap Admin Data. Dipakai di UAT-08: tab Beban non-proyek butuh `workload:read_all` (dimiliki SA), sedangkan impor dan tambah beban butuh `import:run` dan `master_data:write` (dimiliki Admin Data) |
| `uat_adminit` | `admin_it` | Tim J&C | Membuat akun uji lain lewat halaman Kelola user, serta skenario UAT-22 dan UAT-34 |

Akun `uat_adminit` dibuat lewat perintah di server staging, lalu akun lain cukup dibuat Admin IT lewat halaman **Kelola user** (DIG-243). Perintah di server (password diminta lewat prompt):

```bash
docker compose -f compose.prod.yaml --env-file staging.env exec -it api python -m app.modules.auth.create_user --username uat_anggota --full-name "Peserta UAT Anggota" --resource-id <ID anggota>
docker compose -f compose.prod.yaml --env-file staging.env exec api python -m app.modules.auth.set_roles --username uat_anggota --role anggota_tim
```

Ulangi untuk akun lain dengan peran masing-masing. Akun dengan dua peran cukup memakai `--role` dua kali, misalnya `--role system_analyst --role admin_data` untuk `uat_sa_admdata`.

## Persiapan

1. Staging berjalan dengan versi `main` terakhir dan endpoint `/api/v1/health/ready` membalas `200`.
2. Basis data staging diisi data sintetis lewat `docker compose -f compose.prod.yaml --env-file staging.env exec api python -m synthetic.load --with-trello` (lihat [STAGING.md](STAGING.md)), sehingga semua peserta melihat data yang sama. Perintah ini hanya berjalan bila D-01 sampai D-11 masih kosong. Bila sesi mencakup UAT-06, UAT-07, atau UAT-10 (uji internal atau sesi yang didampingi), jalankan juga `--trello-only --uat` dengan `--seed` dan `--as-of` yang sama: opsi ini menyisakan satu identitas Trello dan list "QA" yang belum terpetakan, memuat riwayat commit sintetis, dan mencetak ID anggota untuk `uat_anggota`. Form UAT untuk PuTI tidak memuat ketiga skenario itu, jadi sesi PuTI memakai data tanpa `--uat`. Setelah uji internal, jalankan `--trello-only` tanpa `--uat` untuk mengembalikan pemetaan. Data ini fiktif dan tidak memuat data pribadi anggota PuTI.
3. Di laptop fasilitator, buat berkas uji dengan `python -m synthetic --seed 42 --as-of 2026-11-06 --dirty` (hasilnya berupa CSV di `synthetic-output`, tidak mengisi basis data), lalu siapkan:
   - `raw/project_plan/project_plan_PRJ-001.csv` (bersih) untuk UAT-04,
   - `dirty/raw/project_plan/` satu berkas kotor untuk UAT-05,
   - satu CSV beban non-proyek dari `final_sources/workload_items.csv` untuk UAT-08.
4. Tahan deploy otomatis selama sesi (lihat [STAGING.md](STAGING.md) langkah 4) agar aplikasi tidak berganti versi di tengah pengujian.
5. Cetak atau bagikan lembar hasil di bagian akhir dokumen ini.

## Cara menjalankan dan mencatat

- Fasilitator membacakan tujuan skenario, peserta menjalankan langkahnya sendiri. Fasilitator tidak menunjukkan tombol kecuali peserta meminta bantuan, dan permintaan bantuan dicatat di kolom catatan.
- Status hasil:
  - **Berhasil**: semua hasil yang diharapkan muncul.
  - **Berhasil dengan catatan**: fungsi berjalan, tetapi ada kekurangan yang tidak menghalangi tujuan skenario, misalnya label membingungkan.
  - **Gagal**: salah satu hasil yang diharapkan tidak muncul atau muncul salah.
- Peserta PuTI mengisi hasil lewat Google Form UAT gabungan J&C dan tWinner (https://forms.gle/NRb5jsMVV1iCPWS39). Form memuat 18 skenario dengan urutan: skenario J&C yang hanya membaca data (UAT-13, UAT-14, UAT-15, UAT-18, UAT-16), skenario tWinner UAT-23 sampai UAT-33, lalu skenario J&C yang mengubah data (UAT-09, UAT-11), ditutup kuesioner SUS. Skenario lain di dokumen ini dijalankan fasilitator dan dicatat di lembar hasil. Nomor UAT-23 sampai UAT-33 dipakai tWinner, sehingga skenario Kelola user J&C bernomor UAT-34.
- Setiap temuan berstatus Gagal atau Berhasil dengan catatan dibuat menjadi tiket Jira di bawah DIG-215 (Perbaiki temuan UAT), dengan kode skenario di judulnya.

## Increment 1: integrasi data dan pencatatan kejadian

Fungsi yang dibangun pada Iterasi 1 (minggu ke-7 sampai ke-9).

| Kode | Peran | Tujuan | Langkah | Hasil yang diharapkan | FR | ISO/IEC 25010 | Story |
| --- | --- | --- | --- | --- | --- | --- | --- |
| UAT-01 | Semua | Masuk dan keluar aplikasi | 1. Buka halaman login. 2. Masukkan password salah. 3. Masukkan password benar. 4. Keluar. | Password salah ditolak dengan pesan umum yang tidak menyebut akun mana yang salah. Password benar membuka halaman awal sesuai peran. Setelah keluar, halaman data tidak bisa dibuka tanpa login ulang. | FR-12 | Security: authenticity | DIG-17 |
| UAT-02 | Admin Data | Mengelola data proyek | 1. Buka Data, tab Proyek. 2. Tambah proyek baru. 3. Ubah tanggal selesai rencananya. 4. Cari proyek tersebut di daftar. | Proyek tersimpan dengan ID otomatis. Perubahan tanggal tampil di daftar. Isian yang tidak valid, misalnya tanggal selesai sebelum tanggal mulai, ditolak dengan pesan di dekat isiannya. | FR-01 | Functional completeness | DIG-20 |
| UAT-03 | Admin Data, System Analyst | Mengelola anggota, peran, dan hari libur | 1. Dengan `uat_admdata`, tab Anggota: tambah satu anggota. 2. Tab Peran: lihat daftar peran. 3. Tab Hari libur: tambah satu tanggal libur. 4. Dengan `uat_sa`, buka tab Ketersediaan pada bulan tanggal libur tadi. | Anggota dan hari libur tersimpan dan tampil di daftar. Hari libur baru ikut ditandai di kalender Ketersediaan. Langkah 4 memakai `uat_sa` karena tab Ketersediaan tidak tampil untuk peran Admin Data. | FR-01 | Functional completeness | DIG-21, DIG-23 |
| UAT-04 | Admin Data | Mengimpor Project Plan | 1. Tab Impor dataset, Impor Project Plan. 2. Pilih berkas `project_plan_PRJ-001.csv`. 3. Periksa pemetaan kolom otomatis. 4. Jalankan impor. 5. Buka tab Task. | Proyek terbaca dari nama berkas. Kolom berbahasa Indonesia terpetakan otomatis ke atribut staging. Ringkasan impor menampilkan jumlah baris. Task proyek tersebut muncul di tab Task. | FR-02, FR-03 | Functional completeness | DIG-25, DIG-29 |
| UAT-05 | Admin Data, System Analyst | Melihat baris yang ditolak | 1. Impor satu berkas Project Plan kotor. 2. Buka tab Kualitas data. 3. Pilih satu aturan, klik Lihat baris. 4. Unduh CSV baris ditolak. | Laporan menampilkan jumlah baris diperiksa, ditolak, dan peringatan. Setiap baris ditolak menyebut aturan, karakteristik ISO/IEC 25012, dan alasannya. CSV berisi baris yang sama dengan di layar. | FR-04 | Functional correctness | DIG-31, DIG-32 |
| UAT-06 | Admin Data | Memetakan identitas anggota antar tool | 1. Tab Alias identitas. 2. Filter sumber Trello, pilih satu identitas yang belum terpetakan. 3. Petakan ke anggota yang sesuai. | Identitas berpindah ke status Dipetakan dan jumlah identitas belum terpetakan berkurang satu. Identitas dari riwayat commit tampil dengan alamat surel tersamar, misalnya `s***@devti.example`. | FR-03 | Functional correctness, Security: confidentiality | DIG-24, DIG-19 |
| UAT-07 | Admin Data | Memetakan list Trello dan membentuk event log | 1. Tab Pemetaan Trello, centang Hanya yang belum dipetakan. 2. Pada list QA, pilih Status task Dalam QA (Phase boleh diisi Pengujian), lalu simpan. 3. Klik Bentuk ulang event log. | Pemetaan tersimpan. Event log terbentuk ulang tanpa pesan galat. Di Process Map (UAT-16), aktivitas yang tadinya bernama list (QA) berganti menjadi status yang dipetakan; aktivitas mengikuti Status task, sedangkan Phase tidak menambah aktivitas. | FR-03, FR-07 | Functional completeness | DIG-26, DIG-37 |
| UAT-08 | System Analyst merangkap Admin Data (`uat_sa_admdata`) | Mengimpor beban non-proyek | 1. Tab Beban non-proyek. 2. Impor CSV beban non-proyek. 3. Tambah satu beban secara manual. | Baris yang lolos tersimpan, baris yang tidak lolos dilaporkan beserta alasannya. Beban manual tampil di daftar. | FR-02 | Functional completeness | DIG-30 |
| UAT-09 | System Analyst | Mencatat change request | 1. Tab Riwayat perubahan, klik Catat perubahan. 2. Pilih jenis change request, proyek, dan task terdampak. 3. Isi keputusan dan mode resolusi tambah durasi, lalu simpan. 4. Buka Riwayat satu task untuk task tersebut. | Kejadian tersimpan dan tampil di riwayat dengan keputusan dan peminta. Riwayat task memuat kejadian tersebut. Timeline (UAT-14) menandai task dengan penanda CR / prioritas. | FR-05 | Functional completeness, Security: accountability | DIG-33 |
| UAT-10 | Anggota Tim | Mencatat hambatan dan overrun pada task sendiri | 1. Buka Task saya. 2. Pada satu task berstatus Dikerjakan atau Dalam QA, pilih Tandai terhambat dan isi tanggalnya. 3. Pilih Hambatan selesai. 4. Pada task yang lewat rencana, pilih Catat overrun. | Hanya task milik akun ini yang tampil. Status hambatan dan overrun tercatat dengan tanggal yang diisi dan langsung terlihat di daftar. | FR-05 | Functional appropriateness | DIG-34 |
| UAT-11 | Kaur/Asman | Mencatat ketidakhadiran mendadak dan mengalihkan task | 1. Tab Ketersediaan, klik Catat ketidakhadiran. 2. Pilih anggota, isi tanggal, lalu hilangkan centang Sudah diketahui saat sprint planning (bawaannya tercentang). 3. Simpan, lalu pilih Alihkan task. 4. Pilih pengganti dari kandidat dan tanggal pengalihan. | Formulir tidak meminta alasan ketidakhadiran. Ketidakhadiran tampil di kalender sebagai Mendadak. Daftar task terdampak muncul, kandidat pengganti tersedia, dan setelah dialihkan penugasan lama ditutup per tanggal pengalihan. | FR-06 | Functional correctness, Security: confidentiality | DIG-35 |
| UAT-12 | Admin Data | Memperbarui status task | 1. Tab Task, pilih satu task berjalan. 2. Ubah statusnya menjadi selesai dengan tanggal selesai aktual. | Status dan tanggal aktual tersimpan. Bar aktual task di Timeline berhenti di tanggal tersebut. | FR-05 | Functional correctness | DIG-36 |

## Increment 2: model kondisi aktual dan visualisasi

Fungsi yang dibangun pada Iterasi 2 (minggu ke-10 sampai ke-12). Skenario UAT-14 dan UAT-15 sekaligus menguji kriteria penerimaan e: peserta menemukan task yang melewati jadwal dan task yang terdampak tanpa membuka Project Plan.

| Kode | Peran | Tujuan | Langkah | Hasil yang diharapkan | FR | ISO/IEC 25010 | Story |
| --- | --- | --- | --- | --- | --- | --- | --- |
| UAT-13 | Kaur/Asman | Melihat ringkasan seluruh proyek aktif | 1. Buka halaman Digital Twin. 2. Baca kartu ringkasan. | Kartu menampilkan jumlah proyek aktif, proyek yang proyeksi selesainya melewati target, resource overload, dan anggota multi-role. Angka overload cocok dengan tab Beban Resource. | FR-09, FR-11 | Functional appropriateness | DIG-40 |
| UAT-14 | System Analyst | Menemukan task yang melewati jadwal rencana | 1. Tab Timeline, pilih satu proyek. 2. Aktifkan Terlambat saja. 3. Arahkan kursor ke satu bar. | Gantt menampilkan bar rencana dan aktual per task dan per fase. Filter menyisakan task yang lewat rencana. Penanda blocker, overrun, CR, hotfix, dan hari libur tampil di bar terkait. | FR-09 | Functional correctness | DIG-41 |
| UAT-15 | System Analyst | Menelusuri dampak keterlambatan | 1. Tab Dependency, pilih proyek yang sama dengan UAT-14. 2. Pilih task terlambat dari UAT-14. 3. Isi keterlambatan yang dirambatkan, misalnya 3 hari kerja. | Network diagram membedakan dependency hard dan soft serta menandai jalur kritis. Task yang terdampak task terpilih tersorot, dan estimasi dampak menunjukkan pergeseran tanggal selesai. | FR-10 | Functional correctness | DIG-42 |
| UAT-16 | System Analyst | Melihat alur kerja aktual | 1. Tab Process Map, pilih proyek dan rentang tanggal. 2. Geser slider frekuensi. 3. Klik satu aktivitas. | Directly-follows graph tampil dengan frekuensi dan durasi antar aktivitas. Slider menyembunyikan jalur jarang. Klik aktivitas menyorot jalur masuk dan keluarnya. | FR-08 | Functional appropriateness | DIG-38 |
| UAT-17 | System Analyst | Mengekspor event log | 1. Unduh `GET /api/v1/data/event-log.xes` (lewat Swagger atau tautan unduhan yang disiapkan fasilitator). 2. Buka berkas di pm4py, ProM, atau Disco. | Berkas terbuka tanpa galat. Setiap event memiliki `concept:name`, `time:timestamp`, dan `org:resource`, dan jumlah case sama dengan yang tampil di Process Map. | FR-07 | Compatibility: interoperability | DIG-39 |
| UAT-18 | Kaur/Asman | Menemukan anggota yang overload | 1. Tab Beban Resource. 2. Pilih filter proyek atau peran. 3. Aktifkan Overload saja. 4. Klik satu sel. | Heatmap menampilkan RLI per anggota per minggu dengan legenda kategori. Filter menyisakan anggota yang punya minggu overload. Rincian sel memuat beban proyek, beban non-proyek, kapasitas, hari tersedia, dan jumlah task aktif pembentuk RLI. | FR-11 | Functional correctness | DIG-43 |
| UAT-19 | System Analyst | Menyediakan data final untuk tWinner | 1. Unduh paket final sources (11 CSV). 2. Perwakilan tWinner membaca view RLI dengan role basis data read-only. | Paket berisi 11 CSV D-01 sampai D-11 dengan kolom sesuai data contract. Role tWinner bisa membaca tetapi tidak bisa mengubah data. | FR-13 | Compatibility: interoperability, Security: confidentiality | DIG-44 |

## Lintas increment: pembatasan akses dan ketersediaan layanan

| Kode | Peran | Tujuan | Langkah | Hasil yang diharapkan | FR | ISO/IEC 25010 | Story |
| --- | --- | --- | --- | --- | --- | --- | --- |
| UAT-20 | Anggota Tim | Memastikan data anggota lain tidak terbuka | 1. Login sebagai `uat_anggota`. 2. Periksa menu dan tab Data yang tampil. 3. Buka tab Task. 4. Ketik langsung alamat `/data/ketersediaan` di browser. 5. Ketik langsung alamat `/digital-twin`. | Menu Digital Twin, Simulasi, dan Evaluasi tidak tampil. Tab Beban non-proyek, Riwayat perubahan, Ketersediaan, Alias identitas, Impor dataset, Kualitas data, dan Pemetaan Trello tidak tampil. Tab Task hanya memuat task yang ditugaskan ke akun ini. Alamat `/data/ketersediaan` langsung dialihkan ke tab pertama yang boleh dibuka (Proyek), dan `/digital-twin` menampilkan halaman Tidak punya akses. | FR-12 | Security: confidentiality | DIG-18, DIG-19 |
| UAT-21 | Kaur/Asman, System Analyst | Memastikan fungsi impor dan ubah master data hanya untuk Admin Data | 1. Login sebagai `uat_kaur`, lalu `uat_sa`. 2. Periksa tab Data yang tampil dan tombol tambah atau ubah. | Kedua peran dapat membaca proyek, anggota, dan task, tetapi tab Impor dataset, Alias identitas, dan Pemetaan Trello tidak tampil, dan tidak ada tombol ubah master data. | FR-12 | Security: confidentiality, integrity | DIG-18 |
| UAT-22 | Admin IT | Memeriksa ketersediaan layanan | 1. Buka `/api/v1/health` dan `/api/v1/health/ready`. | Keduanya membalas `200`. `ready` menyatakan basis data terhubung. | FR-14 | Reliability: availability | DIG-49 |
| UAT-34 | Admin IT | Mengelola akun pengguna | 1. Login sebagai `uat_adminit`, buka Kelola user. 2. Tambah akun dengan role System Analyst. 3. Ubah role akun tersebut, lalu reset password-nya. 4. Nonaktifkan akun itu dan coba login dengannya. 5. Coba lepas role Admin IT dari akun sendiri. 6. Login sebagai `uat_sa` dan buka alamat `/pengguna`. | Akun baru bisa login dengan role yang dipilih. Password lama tidak berlaku setelah reset. Akun nonaktif tidak bisa login. Langkah 5 ditolak dengan pesan. Menu Kelola user hanya tampil untuk Admin IT, dan `uat_sa` mendapat halaman Tidak punya akses. | FR-12 | Security: confidentiality, accountability | DIG-243 |

## Kriteria penerimaan

Mengacu pada proposal subbab III.3.3, sistem dinyatakan memenuhi kebutuhan apabila:

1. Seluruh skenario UAT fungsi utama berstatus Berhasil, dan kekurangan yang ditemukan tercatat untuk perbaikan.
2. Data yang lolos validasi dapat membentuk model kondisi aktual, sedangkan baris yang tidak lolos tercatat beserta alasannya (UAT-05).
3. Skor SUS rata-rata minimal 68 ([SUS.md](SUS.md)).
4. System Analyst dan Kaur/Asman menyatakan melalui wawancara penutup bahwa gambaran kondisi proyek dapat diperoleh tanpa konsolidasi data secara manual.
5. Peserta dapat menunjukkan task yang melewati jadwal beserta task yang terdampak melalui Gantt chart dan network diagram tanpa membuka Project Plan (UAT-14 dan UAT-15).

Fungsi utama yang dimaksud kriteria 1 adalah integrasi data (UAT-04 sampai UAT-07), pencatatan perubahan dan hambatan (UAT-09 sampai UAT-11), visualisasi (UAT-13 sampai UAT-18), dan pembatasan akses (UAT-20 dan UAT-21).

## Status kesiapan per 29 November 2026

Skenario berikut bergantung pada story yang belum Done. Bila story tersebut belum selesai saat UAT, skenarionya dijalankan sebatas bagian yang sudah ada dan dicatat sebagai Berhasil dengan catatan.

| Skenario | Bergantung pada | Keterangan |
| --- | --- | --- |
| UAT-04 | DIG-29 (PR #61) | Transformasi staging ke tabel final |
| UAT-06 | DIG-27 | Identitas riwayat commit muncul bila data dimuat dengan `synthetic.load --uat`, atau setelah berkas `git log` diunggah lewat `POST /data/imports/teamgit` |
| UAT-18 | DIG-43 | Heatmap sudah ada di main; story belum ditutup |
| UAT-19 | DIG-44 (PR #62, DIG-191) | Paket CSV dan role basis data tWinner |
| UAT-22 | DIG-49 | Membutuhkan server staging |

## Lembar hasil

Tanggal: ______________ · Fasilitator: ______________ · Versi aplikasi (commit): ______________

| Kode | Peserta | Status (Berhasil / Berhasil dengan catatan / Gagal) | Butuh bantuan? | Catatan dan temuan | Tiket Jira |
| --- | --- | --- | --- | --- | --- |
| UAT-01 | | | | | |
| UAT-02 | | | | | |
| UAT-03 | | | | | |
| UAT-04 | | | | | |
| UAT-05 | | | | | |
| UAT-06 | | | | | |
| UAT-07 | | | | | |
| UAT-08 | | | | | |
| UAT-09 | | | | | |
| UAT-10 | | | | | |
| UAT-11 | | | | | |
| UAT-12 | | | | | |
| UAT-13 | | | | | |
| UAT-14 | | | | | |
| UAT-15 | | | | | |
| UAT-16 | | | | | |
| UAT-17 | | | | | |
| UAT-18 | | | | | |
| UAT-19 | | | | | |
| UAT-20 | | | | | |
| UAT-21 | | | | | |
| UAT-22 | | | | | |
| UAT-34 | | | | | |
