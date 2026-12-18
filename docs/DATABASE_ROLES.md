# Role dan Schema Basis Data

Ringkasan hak akses basis data bersama J&C dan tWinner sesuai `docs/DATA_CONTRACT.md` bagian 4 (DIG-12). Semua role dan schema dibuat lewat migrasi Alembic; hanya **login dan password** yang diatur admin di luar repository.

## Role

| Role | Dipakai oleh | Hak | Dibuat di |
| --- | --- | --- | --- |
| Pemilik basis data (mis. `puti` di `compose.yaml`) | Alembic saat menjalankan migrasi | Pemilik semua tabel; membuat dan mengubah struktur | Saat basis data dibuat |
| `jc_app` | Backend bersama (FastAPI), termasuk modul simulasi, evaluasi, dan DSS tWinner | `SELECT`, `INSERT`, `UPDATE`, `DELETE` di schema `public` dan `twinner`; hanya `SELECT` pada `alembic_version`; tanpa DDL dan tanpa `TRUNCATE` di kedua schema | Migrasi `0014` (DIG-223), hak di `twinner` lewat `0037` (DIG-191) |
| `twinner_reader` | Akses tWinner dari luar backend bersama (analisis, aplikasi terpisah) | Hanya `SELECT` pada D-01 sampai D-11 dan objek bagian 7.1 data contract (`resource_load_index`, `resource_skills`, `change_event_details`), diberikan per objek | Migrasi `0037` (DIG-191) |

## Schema

| Schema | Pemilik isi | Keterangan |
| --- | --- | --- |
| `public` | J&C | Final sources D-01 s.d. D-11 dan tabel internal J&C |
| `twinner` | tWinner | Skenario, snapshot baseline, hasil simulasi, KPI, dan DSS tWinner. Fitur J&C tidak menulis ke sini; `jc_app` baca-tulis data hanya karena modul tWinner berjalan di backend yang sama, tanpa `CREATE` |

## Perilaku migrasi `0014`

- `jc_app` dibuat **NOLOGIN tanpa password**, karena kredensial tidak boleh ada di repository.
- Hak `jc_app` berlaku untuk semua tabel yang sudah ada, dan lewat *default privileges* juga untuk tabel dan sequence yang dibuat migrasi berikutnya oleh role pemilik yang sama. Migrasi baru tidak perlu menulis `GRANT` lagi.
- Migrasi harus dijalankan role yang boleh membuat role (superuser atau `CREATEROLE`).
- Downgrade mencabut semua hak `jc_app` dan menghapus schema `twinner` **tanpa CASCADE**: bila tWinner sudah punya tabel di sana, downgrade gagal sehingga data tWinner tidak terhapus.
- Role `jc_app` tidak dihapus saat downgrade karena role berlaku untuk seluruh server PostgreSQL dan bisa masih dipakai basis data lain.

## Perilaku migrasi `0037`

- `twinner_reader` dibuat **NOLOGIN tanpa password**, sama seperti `jc_app`.
- Hak `SELECT` diberikan **per objek** sesuai data contract bagian 3 dan 7.1, tidak lewat *default privileges*. Tabel internal J&C (akun aplikasi, `audit_log`, `resource_alias`, `rli_snapshot`, staging) tidak terbaca, dan tabel baru tetap tertutup sampai dicantumkan di data contract lalu diberi `GRANT` di migrasi.
- View `resource_load_index` terbaca tanpa hak ke `rli_snapshot`, karena view dijalankan dengan hak pemiliknya.
- `jc_app` mendapat baca-tulis data dan `USAGE` sequence di schema `twinner`, termasuk tabel dari migrasi tWinner berikutnya lewat *default privileges*. `CREATE` di schema itu tetap tidak diberikan.
- Downgrade mencabut semua hak di atas. Role `twinner_reader` tidak dihapus, alasannya sama dengan `jc_app`.

## Mengaktifkan login `jc_app` (staging dan production)

Dijalankan admin basis data sekali, di luar repository. Password disimpan di secret server, bukan di `.env.example` atau dokumen.

```sql
ALTER ROLE jc_app LOGIN PASSWORD '<password-kuat>';
-- Hanya bila tWinner butuh akses baca dari luar backend bersama:
ALTER ROLE twinner_reader LOGIN PASSWORD '<password-kuat-lain>';
```

Lalu backend memakai `jc_app` di `DATABASE_URL`, sedangkan migrasi tetap dijalankan dengan kredensial pemilik basis data. Pemisahan kredensial migrasi dan aplikasi diatur di pipeline deploy staging (DIG-205).

Untuk development lokal tidak ada yang perlu diubah: backend dan migrasi tetap memakai user `puti` dari `compose.yaml`.

## Kesepakatan dengan tWinner

Sebelumnya role penulis untuk schema `twinner` belum ditetapkan. Setelah modul tWinner digabung ke backend bersama (PR #72), penulisnya adalah backend itu sendiri dengan role `jc_app`, sehingga tidak perlu role penulis terpisah. Perubahan ini tercatat di data contract v1.2 dan dikonfirmasi tWinner di DIG-197.
