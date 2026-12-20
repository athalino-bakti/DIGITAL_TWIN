# Panduan impor data (DIG-219)

Panduan ini menjelaskan cara memasukkan data sumber PuTI ke aplikasi Digital Twin, memuatnya ke
final sources, dan memeriksa kualitasnya. Isinya mengikuti aplikasi per 18 Desember 2026,
termasuk impor TeamGit dan hitung ulang RLI di akhir ETL.

- **Bagian A** untuk **Administrator Data** yang mengimpor data lewat halaman **Data**.
- **Bagian B** untuk **admin**: akun dan peran (Admin IT), kredensial, jadwal impor, ETL, dan
  pemantauan di server.

Rincian teknis pipeline ada di [IMPORT_PIPELINE.md](IMPORT_PIPELINE.md), konektor Trello di
[TRELLO_API.md](TRELLO_API.md), dan aturan kualitas data di
[DATA_QUALITY_RULES.md](DATA_QUALITY_RULES.md).

## Gambaran alur

| Sumber | Cara masuk | Tujuan | Menu |
| --- | --- | --- | --- |
| Project Plan (CSV/XLSX) | Unggah manual | `staging_project_plan` | Data > Impor dataset |
| Riwayat kartu Trello | Job impor lewat Trello API, terjadwal atau manual dari server | `staging_trello_action` | Dijalankan admin (Bagian B) |
| Pemetaan list Trello | Diisi manual setelah impor Trello | `trello_list_mapping` | Data > Pemetaan Trello |
| Alias identitas | Diisi manual | `resource_alias` | Data > Alias identitas |
| Beban non-proyek (D-08) | Unggah CSV | `workload_items` | Data > Beban non-proyek > Impor CSV |
| Hari libur (D-11) | Ambil dari Google Calendar, atau isi manual | `holidays` | Data > Hari libur |
| Riwayat commit TeamGit | Unggah keluaran `git log` lewat API | `staging_commit` | Dijalankan Administrator Data (Bagian B.5) |
| Staging ke final sources | ETL, dijalankan dari tab **Impor dataset** setelah unggah Project Plan, atau dari API atau server | `tasks`, `task_dependencies`, `assignments` | Dijalankan admin atau Administrator Data (Bagian B.4) |

Data Project Plan dan Trello masuk ke **staging** apa adanya. Validasi kualitas data (DIG-31)
memeriksa setiap impor, lalu ETL (DIG-29) menormalisasi dan memuatnya ke final sources. Hasil
validasi bisa dilihat di **Data > Kualitas data** (A.8).

---

## Bagian A. Panduan pengguna (Administrator Data)

### A.1 Peran yang dibutuhkan

| Pekerjaan | Izin | Peran |
| --- | --- | --- |
| Unggah Project Plan, pemetaan list Trello | `import:run` | Administrator Data |
| Alias identitas | `master_data:write` | Administrator Data |
| Impor CSV beban non-proyek | `import:run` untuk tombol **Impor CSV**, ditambah `workload:read_all` untuk membuka tab **Beban non-proyek** | Administrator Data **dan** System Analyst (atau Kaur/Asman) |
| Melihat riwayat job impor dan tab **Kualitas data** | `data_quality:read` | Administrator Data, System Analyst |
| Menjalankan ETL dari tab **Impor dataset** atau lewat API | `import:run` | Administrator Data |
| Mengambil atau mengubah hari libur | `master_data:write` | Administrator Data |

Tab halaman Data dikelompokkan menjadi **Master data**, **Impor dan pemeriksaan**, dan **Task dan
pencatatan**. Panel **Alur penggunaan sesuai peran kamu** di atasnya memuat urutan langkah untuk
akun yang sedang dipakai.

Tab yang tidak sesuai peran akun tidak ditampilkan. Bila tab yang dibutuhkan tidak muncul,
minta admin menambahkan perannya (Bagian B.1).

### A.2 Urutan kerja yang disarankan

1. Pastikan master data sudah lengkap: proyek (D-01) dan anggota (D-02). Di awal tahun, isi
   hari libur tahun itu (A.7).
2. Minta admin menjalankan impor Trello (Bagian B.3), lalu petakan list Trello (A.4).
3. Unggah Project Plan setiap proyek (A.3).
4. Petakan alias identitas yang belum dikenali (A.5).
5. Impor beban non-proyek bila ada (A.6).
6. Jalankan ETL dengan tombol **Jalankan ETL** setelah unggah Project Plan (A.3) atau lewat B.4,
   lalu periksa hasilnya di **Data > Kualitas data** (A.8).

Alias dan pemetaan list cukup diisi sekali. Setelah impor berikutnya, cek lagi apakah ada
list atau identitas baru yang belum dipetakan.

### A.3 Unggah Project Plan

Menu **Data > Impor dataset**.

![Pratinjau dan pemetaan kolom Project Plan](img/panduan-impor/01-impor-pratinjau.png)

1. **Proyek.** Pilih proyek dari daftar, atau biarkan **Ambil dari nama berkas** bila nama
   berkasnya berpola `project_plan_PRJ-xxx.csv` atau `.xlsx`.
2. **Berkas.** Pilih berkas `.csv` (UTF-8, pemisah `,` atau `;`) atau `.xlsx`, paling besar
   5 MB dan 10.000 baris data. Pratinjau langsung dibuat tanpa menyimpan apa pun.
3. **Sheet.** Untuk XLSX dengan beberapa sheet, pilih sheet yang berisi rencana. Pemetaan kolom
   dimulai ulang setiap ganti sheet.
4. **Periksa ringkasan.** Kotak hijau menyebut jumlah baris yang siap diimpor. Kotak merah
   berarti struktur berkas bermasalah, dan tombol impor dikunci sampai masalahnya beres.
5. **Periksa pemetaan kolom.** Judul kolom templat (Kode, Fitur, Task, Peran, PIC, Kompleksitas,
   Prioritas, Estimasi (hari), Mulai/Selesai Rencana, Mulai/Selesai Aktual, Status,
   Bergantung Pada, Catatan) dikenali otomatis. Bila judul kolom di berkas berbeda, pilih atribut
   yang benar di kolom **Atribut staging**. Pilih **Tidak dipetakan** untuk kolom yang tidak
   dipakai; isinya tetap disimpan di kolom `raw`. Kode task dan nama task **wajib** terpetakan.
   Klik **Kembalikan pemetaan otomatis** untuk membatalkan semua perubahan.
6. **Periksa pratinjau.** Tabel menampilkan 20 baris pertama sesuai pemetaan.
7. Klik **Impor N baris ke staging**.

![Notifikasi impor tersimpan](img/panduan-impor/02-impor-tersimpan.png)

8. **Jalankan ETL.** Notifikasi impor memuat tombol **Jalankan ETL untuk PRJ-xxx** (DIG-249).
   ETL tidak berjalan otomatis, jadi impor beberapa berkas dulu tetap boleh. Tombol dikunci
   selama ETL berjalan. Ringkasan hasil menyebut jumlah baris Project Plan, task yang ditambah,
   diperbarui, tidak berubah, dan ditolak, dependency yang ditolak, serta jumlah masalah dan
   konflik. Dari ringkasan itu ada tautan ke **Kualitas data** (A.8) dan, bila ada konflik,
   ke **Konflik impor** (B.4). ETL tidak membentuk ulang event log; klik **Bentuk ulang event
   log** di tab **Pemetaan Trello** (A.4) bila perlu.

Hal yang perlu diketahui:

- Nilai sel disimpan **apa adanya**. Format tanggal, nama PIC, status, dan dependency belum
  diperiksa di tahap ini, melainkan saat validasi dan ETL.
- Bila berkas yang sama persis sudah pernah diimpor untuk proyek itu, muncul peringatan kuning.
  Mengimpor lagi tetap boleh dan menghasilkan batch baru; ETL memakai batch sukses terakhir per
  proyek.
- Setiap impor tercatat sebagai job `project_plan` di riwayat job impor, termasuk yang gagal.

### A.4 Pemetaan list Trello

Menu **Data > Pemetaan Trello**. List papan Trello muncul otomatis setelah impor Trello pertama.

![Pemetaan list Trello](img/panduan-impor/03-pemetaan-trello.png)

1. Centang **Hanya yang belum dipetakan** untuk fokus ke list baru.
2. Klik **Isi dari usulan** untuk mengisi status dan phase dari nama list (misalnya "In Progress"
   menjadi `in_progress`, "QA" menjadi `in_qa`). Usulan hanya isian awal dan **tidak tersimpan**
   sebelum diperiksa.
3. Sesuaikan **Status task** dan **Phase** tiap list. Phase boleh **Tidak ditentukan** bila list
   tidak mewakili fase tertentu.
4. Klik **Simpan**.

Pemetaan ini menentukan cara perpindahan kartu antar list terbaca di event log dan Process Map.
Impor Trello berikutnya tidak pernah mengubah pemetaan yang sudah disimpan.

### A.5 Alias identitas

Menu **Data > Alias identitas**. Satu anggota bisa punya nama berbeda di tiap sumber, misalnya
akun Trello `@hendrawira`, email commit, dan nama PIC "Hendra W." di Project Plan. Alias
menghubungkan semuanya ke satu anggota di D-02.

![Alias identitas](img/panduan-impor/04-alias-identitas.png)

1. Bagian **Belum terpetakan** berisi identitas dari data staging yang belum dikenali, diurutkan
   dari yang paling sering muncul. Saring per sumber dengan pilihan **Semua sumber**.
2. Kolom **Anggota** sudah berisi usulan dari kemiripan nama. **Periksa dulu**, ganti bila salah,
   lalu klik **Petakan**.
3. Untuk identitas yang belum muncul di staging, klik **Tambah alias** dan isi sesuai sumbernya:
   - Trello: id member Trello (24 karakter heksadesimal);
   - TeamGit: email author commit;
   - Project Plan: nama PIC persis seperti di berkas.
4. Alias yang salah bisa dipindahkan ke anggota lain (**Pindahkan**) atau dihapus (**Hapus**) di bagian **Sudah terpetakan**.

Satu anggota boleh punya beberapa alias.

### A.6 Impor beban non-proyek (D-08)

Menu **Data > Beban non-proyek**, tombol **Impor CSV**.

![Impor beban non-proyek](img/panduan-impor/05-impor-beban.png)

1. Siapkan CSV UTF-8 berpemisah koma dengan baris judul:
   `item_id, resource_id, item_type, related_project_id, received_date, started_date,
   resolved_date, severity, is_hotfix`.
   Tanggal berformat `YYYY-MM-DD`, `is_hotfix` berisi `true` atau `false`.
2. Pilih berkas. Aplikasi memeriksa semua baris lebih dulu.
3. Bila ada kesalahan, tabel menampilkan nomor baris, kolom, dan pesannya, dan **tidak ada data
   yang disimpan**. Perbaiki berkas lalu pilih ulang.
4. Bila semua baris benar, klik **Impor**. Baris dengan `item_id` yang sudah ada akan diperbarui,
   dan `item_id` kosong diberi nomor otomatis, jadi impor ulang tidak menggandakan data.

### A.7 Hari libur dari Google Calendar

Menu **Data > Hari libur**. Hari libur dipakai untuk menghitung hari kerja di heatmap beban,
mandays, dan jadwal.

1. Pilih tahun dengan tombol **‹** dan **›**.
2. Klik **Ambil dari Google Calendar**. Aplikasi mengambil daftar libur Indonesia tahun itu dan
   menampilkannya dulu untuk ditinjau, belum disimpan.
3. Libur nasional sudah tercentang. Perayaan (ditandai "perayaan, bukan hari libur") tidak
   dicentang otomatis; centang hanya bila memang libur di PuTI. Tanggal yang sudah tercatat
   ditandai "sudah tercatat" dan tidak diubah. Cocokkan dengan SKB tiga menteri sebelum
   menyimpan.
4. Klik **Simpan N hari libur**.
5. Cuti bersama atau libur khusus yang tidak ada di Google Calendar ditambahkan lewat
   **Tambah manual**. Hari libur yang salah bisa diubah atau dihapus dari tabel.

Bila muncul pesan bahwa kunci Google Calendar belum diisi, minta admin mengisi
`GOOGLE_CALENDAR_API_KEY` (B.2). Sambil menunggu, hari libur tetap bisa diisi manual.

### A.8 Memeriksa kualitas data

Menu **Data > Kualitas data**. Tab ini menampilkan hasil validasi impor terakhir tiap sumber
terhadap aturan Data Dictionary, dikelompokkan menurut karakteristik ISO/IEC 25012.

1. Pilih sumber: **Project Plan**, **Trello**, atau **TeamGit** (terisi setelah riwayat commit
   diunggah, B.5).
2. Ringkasan menunjukkan jumlah baris yang lolos, ditolak, dan diberi peringatan. Baris yang
   **ditolak** tidak masuk ke tabel final; baris dengan **peringatan** tetap masuk.
3. Di **Hasil per aturan**, klik **Lihat baris** untuk melihat baris yang melanggar aturan itu.
4. Di **Baris ditolak dan peringatan**, saring per level atau karakteristik. Perbaiki baris di
   berkas sumber, lalu impor ulang dan jalankan ETL lagi.
5. Klik **Unduh CSV** untuk menyimpan daftar itu sebagai berkas `baris_ditolak_job_<n>.csv`,
   satu baris per temuan dengan nilai aslinya. Isinya mengikuti filter yang sedang dipakai di layar.

Arti setiap kode aturan (`DQ-...`) ada di [DATA_QUALITY_RULES.md](DATA_QUALITY_RULES.md).

### A.9 Pesan yang sering muncul

| Pesan | Penyebab | Yang dilakukan |
| --- | --- | --- |
| Berkas harus .csv atau .xlsx | Format lain, misalnya `.xls` | Simpan ulang sebagai `.xlsx` atau CSV UTF-8 |
| Berkas lebih dari 5 MB | Berkas terlalu besar | Pecah per proyek atau hapus sheet yang tidak dipakai |
| Pilih proyek, atau beri nama berkas berpola project_plan_PRJ-xxx | Proyek tidak dipilih dan nama berkas tidak memuat kode proyek | Pilih proyek di daftar |
| Kolom wajib tidak ditemukan: task_code | Kolom kode task tidak terpetakan | Petakan kolom kode task, atau klik Kembalikan pemetaan otomatis |
| Atribut … dipetakan dari dua kolom | Dua kolom berkas diarahkan ke atribut yang sama | Ubah salah satunya menjadi Tidak dipetakan |
| Nama kolom ganda | Dua judul kolom sama di berkas | Ganti salah satu judul kolom di berkas |
| Impor Project Plan lain sedang berjalan | Ada unggahan lain yang belum selesai | Tunggu sebentar lalu klik impor lagi |
| Kegagalan tercatat di riwayat job impor | Impor gagal setelah pratinjau | Ulangi pratinjau; bila tetap gagal, kirim nomor job ke admin |
| API belum terhubung | Server API mati atau jaringan terputus | Hubungi admin |
| Kunci Google Calendar belum diisi | `GOOGLE_CALENDAR_API_KEY` kosong di server | Isi hari libur manual, minta admin mengisi kunci (B.2) |
| Belum ada impor yang divalidasi (tab Kualitas data) | Belum ada impor sukses untuk sumber itu | Impor dulu sumbernya, lalu buka lagi tab ini |

---

## Bagian B. Panduan admin

Perintah di bawah dijalankan dari folder `backend` dengan virtualenv aktif. Di staging dan
produksi yang memakai Docker Compose, awali dengan
`docker compose -f compose.prod.yaml --env-file staging.env exec api`, misalnya:

```bash
docker compose -f compose.prod.yaml --env-file staging.env exec api python -m app.pipeline.run trello
```

### B.1 Akun dan peran

Akun dikelola **Admin IT** lewat menu **Kelola user** (DIG-243). Aplikasi tidak punya
pendaftaran mandiri; setiap akun dibuat oleh Admin IT.

1. Klik **Tambah akun**, isi username (3 sampai 50 karakter: huruf kecil, angka, titik, `_`
   atau `-`), nama, **password awal** dua kali (minimal 8 karakter), lalu centang perannya.
2. Isi **tautan anggota** bila akun milik anggota tim. Akun ber-peran **Anggota Tim** wajib
   ditautkan, karena Task saya dan heatmap miliknya disaring lewat tautan itu. Satu anggota hanya
   bisa tertaut ke satu akun; anggota yang sudah dipakai akun lain tidak bisa dipilih.
3. Untuk mengubah nama, peran, atau tautan, klik **Ubah** di baris akun.
4. **Reset password** mengganti password akun itu. Token yang sudah terbit tetap berlaku sampai
   kedaluwarsa; bila akun disalahgunakan, **nonaktifkan** akunnya, yang langsung menolak login
   dan token.
5. Admin tidak bisa menonaktifkan akunnya sendiri atau melepas peran Admin IT dari dirinya, dan
   harus selalu tersisa minimal satu Admin IT aktif.

Peran yang dibutuhkan tiap pekerjaan ada di A.1. Setiap perubahan akun tercatat di `audit_log`.

Akun Admin IT pertama, atau pemulihan bila tidak ada Admin IT yang bisa login, dibuat dari
terminal server:

```bash
python -m app.modules.auth.create_user --username davi --full-name "Davi Ardian"
python -m app.modules.auth.set_roles --list
python -m app.modules.auth.set_roles --username davi --role admin_it
```

Di Docker, `create_user` butuh `exec -it` karena password diminta lewat prompt. `set_roles`
mengganti seluruh peran akun, jadi sebutkan semua peran yang ingin dipertahankan.

### B.2 Kredensial Trello dan Google Calendar

1. Buat API key dan token dengan scope **read** di <https://trello.com/app-key>.
2. Isi pengaturan berikut. Di lokal lewat `backend/.env`. Di server, simpan key dan token
   sebagai berkas rahasia di `SECRETS_DIR`, satu berkas per rahasia (lihat
   [SECRETS.md](SECRETS.md)).

   | Variabel | Contoh | Rahasia |
   | --- | --- | --- |
   | `TRELLO_API_ENABLED` | `true` | Tidak |
   | `TRELLO_BOARD_IDS` | `AbCd1234,EfGh5678` (shortLink dari URL papan, dipisah koma) | Tidak |
   | `TRELLO_API_KEY` | | Ya |
   | `TRELLO_API_TOKEN` | | Ya |
   | `NOTIFY_WEBHOOK_URL` | Incoming webhook Slack, Discord, Google Chat, atau Mattermost | Ya |
   | `GOOGLE_CALENDAR_API_KEY` | API key Google Cloud, dibatasi ke Google Calendar API saja | Ya |

3. Uji koneksi dari server yang akan menjalankan impor:

   ```bash
   python -m app.integrations.connectivity
   ```

   Kode keluar `0` berarti DNS, TCP, HTTPS, dan kredensial lolos. Hasil tidak pernah memuat key
   atau token.

### B.3 Menjalankan dan menjadwalkan impor Trello

Jalan manual:

```bash
python -m app.pipeline.run trello
```

| Kode keluar | Arti |
| --- | --- |
| `0` | Berhasil |
| `1` | Gagal setelah semua percobaan; lihat `import_job.error` dan log |
| `2` | Job Trello lain masih berjalan, job baru tidak dimulai |

Impor aman diulang: action yang sudah ada tidak ditulis dua kali. Setelah impor pertama, minta
Administrator Data memetakan list Trello (A.4) dan alias (A.5).

Untuk jadwal berkala, pakai cron atau systemd timer dengan `--trigger schedule`. Contoh lengkap
ada di [IMPORT_PIPELINE.md](IMPORT_PIPELINE.md#menjadwalkan-di-server-staging-dig-49).
Pengaturan retry: `IMPORT_MAX_ATTEMPTS` (bawaan 3), `IMPORT_RETRY_DELAY_SECONDS` (bawaan 60),
dan `IMPORT_STALE_MINUTES` (bawaan 120).

### B.4 Menjalankan ETL ke final sources

ETL memuat batch Project Plan sukses terakhir tiap proyek, digabung dengan riwayat Trello, ke
`tasks`, `task_dependencies`, dan `assignments`. ETL aman diulang. Untuk proyek yang baru
diimpor, jalankan dari tombol **Jalankan ETL** di tab **Impor dataset** (A.3 langkah 8). Untuk
semua proyek sekaligus, atau proyek tanpa impor baru, gunakan API atau terminal server.

- API (izin `import:run`): `POST /api/v1/data/etl/run?project_id=PRJ-001`. Tanpa `project_id`,
  semua proyek yang punya batch dimuat. Proyek tanpa batch Project Plan sukses menjawab 404.
- Terminal:

  ```bash
  python -m app.modules.data.etl.run --project PRJ-001
  python -m app.modules.data.etl.run --all
  ```

  Semua proyek dimuat dalam satu transaksi: gagal di tengah berarti tidak ada yang tersimpan.
  Kode keluar `0` berhasil, `1` bila ada proyek tanpa batch Project Plan.

Setelah semua proyek dimuat, ETL menghitung ulang Resource Load Index untuk tWinner (view
`resource_load_index`) di transaksi yang sama (DIG-44), jadi data yang dibaca Simulasi dan
Evaluasi selalu sesuai hasil ETL terakhir. Perubahan lewat form aplikasi baru ikut terhitung di
ETL berikutnya.

Laporan per proyek memuat jumlah baris yang ditambah, diperbarui, tidak berubah, dan ditolak,
identitas yang belum dipetakan, serta **konflik** dengan perubahan manual. Perubahan yang dibuat
di aplikasi (status task, kompleksitas, change request, blocker) tidak ditimpa ETL; kolom itu
dilaporkan sebagai konflik. Status, tanggal mulai, tanggal selesai aktual, dan DoD ditahan
bersama bila salah satunya konflik, supaya tidak tercampur menjadi kombinasi yang tidak valid.

Konflik dikonfirmasi di **Data > Konflik impor** (DIG-242, izin `master_data:write`). Tiap
baris menampilkan nilai aplikasi, nilai impor, dan siapa yang mengubahnya. Pilih:

- **Pertahankan**: nilai aplikasi tetap dipakai. ETL berikutnya dengan nilai Project Plan yang
  sama tidak menimpanya dan tidak melaporkannya lagi. Bila Project Plan kemudian berubah ke nilai
  lain, nilai baru itu diterapkan seperti biasa.
- **Ambil nilai impor**: nilai Project Plan diterapkan setelah dicek aturan status dan tanggal
  aktual. Status dan tanggal aktual selalu dikonfirmasi bersama.

Setiap keputusan tercatat di audit log beserta nomor job impor asal konfliknya.

### B.5 Mengunggah riwayat commit TeamGit

Belum ada tombol di aplikasi; riwayat commit diunggah lewat API (izin `import:run`, DIG-27).
Rincian field dan aturan pengaitan ada di
[IMPORT_PIPELINE.md](IMPORT_PIPELINE.md#unggah-riwayat-commit-teamgit-dig-27).

1. Di klon repositori proyek, ekspor riwayatnya. Pakai `--output` supaya berkasnya UTF-8:

   ```bash
   git fetch --all
   git log --all --source --date=iso-strict --output=PRJ-001.log
   ```

2. Pratinjau dulu: `POST /api/v1/data/imports/teamgit` dengan `file` berkas tadi dan `dry_run`
   bawaan `true`. Respons memuat jumlah commit, pelanggaran aturan DQ-GIT, dan email yang belum
   dipetakan.
3. Petakan email yang belum dikenali di **Data > Alias identitas**, sumber TeamGit (A.5).
4. Kirim ulang dengan `dry_run=false` untuk menyimpan ke staging. Isi `repository` dengan nama
   yang sama setiap kali; bila dikosongkan, nama diambil dari nama berkas, jadi berkas yang sama
   dengan nama lain (misalnya `PRJ-001 (1).log`) tercatat sebagai repositori lain.

Commit dikaitkan ke task lewat kode `TSK-xxxx` di pesan commit atau nama branch.

### B.6 Memantau job impor

- API: `GET /api/v1/data/import-jobs?source=trello&status=failed&limit=20` dan
  `GET /api/v1/data/import-jobs/{job_id}` (izin `data_quality:read`). Sumber yang tersedia:
  `trello`, `project_plan`, dan `teamgit`.
- Basis data:

  ```sql
  SELECT job_id, source, status, attempts, started_at, finished_at, rows_written, error
  FROM import_job
  ORDER BY started_at DESC
  LIMIT 20;
  ```

- Job yang ditandai `stale: true` masih `running` tetapi melewati `IMPORT_STALE_MINUTES`. Proses
  kemungkinan mati, misalnya karena server restart. Job ini ditutup `failed` otomatis saat job
  sumber yang sama berikutnya dimulai.
- Bila `NOTIFY_WEBHOOK_URL` terisi, job terjadwal yang gagal mengirim notifikasi ke kanal tim.
  Unggahan Project Plan tidak mengirim notifikasi karena pengunggah langsung melihat hasilnya.

| Gejala | Kemungkinan penyebab | Tindakan |
| --- | --- | --- |
| Job Trello gagal dengan kredensial ditolak | Token kedaluwarsa atau tidak punya akses ke papan | Buat token baru, cek akun pemilik token adalah anggota papan |
| Papan tidak ditemukan | shortLink salah di `TRELLO_BOARD_IDS` | Salin 8 karakter setelah `trello.com/b/` |
| Kode keluar `2` terus-menerus | Job lama macet berstatus `running` | Tunggu melewati `IMPORT_STALE_MINUTES`, lalu jalankan ulang |
| Unggahan Project Plan gagal dengan nomor job | Struktur berkas rusak | Lihat `error` job tersebut, minta pengunggah memperbaiki berkas |

### B.7 Memeriksa kualitas data lewat terminal

Laporan kualitas data sudah tersedia di **Data > Kualitas data** (A.8). Validator juga bisa
dijalankan dari terminal, misalnya untuk as-of tertentu atau untuk diolah di spreadsheet.
Validator hanya membaca dan tidak mengubah data.

```bash
python -m app.modules.data.quality.run --database --trello --currentness --as-of 2026-11-22 --out hasil-kualitas
```

Folder `--out` berisi `ringkasan.csv`, `temuan.csv`, `baris_ditolak.csv`, `kelengkapan.csv`, dan
`currentness.csv`. Arti setiap `rule_id` ada di [DATA_QUALITY_RULES.md](DATA_QUALITY_RULES.md).

## Batasan saat ini

- **Ekspor JSON Trello** belum bisa diunggah dari aplikasi; impor Trello hanya lewat Trello API
  (B.3).
- **Impor riwayat commit TeamGit** belum punya tombol di aplikasi; dijalankan lewat API atau
  terminal (B.5).
- Tombol **Jalankan ETL** hanya muncul setelah unggah Project Plan dan hanya memuat proyek
  berkas itu. ETL untuk semua proyek tetap lewat API atau terminal (B.4). ETL tidak membentuk
  ulang event log.
