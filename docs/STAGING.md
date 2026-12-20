# Staging untuk review PuTI (DIG-49)

Staging menjalankan susunan yang sama dengan `compose.prod.yaml` (docs/DEPLOYMENT.md) di satu
server, diperbarui otomatis setiap ada commit di `main` yang lulus CI, dan hanya berisi data
sintetis.

| Bagian | Jira | Status |
| --- | --- | --- |
| Server atau layanan cloud | DIG-204 | IDCloudHost Cloud VPS, 2 vCPU, 4 GB RAM, 40 GB disk, Jakarta |
| Deploy otomatis dari CI | DIG-205 | Aktif: workflow `Deploy staging` dan `ops/deploy/deploy.sh` |
| HTTPS dan domain | DIG-206 | Reverse proxy Caddy (profil `https`), bagian *Domain dan HTTPS* |
| Data sintetis | DIG-49 | `python -m synthetic.load` |

## Kebutuhan server

- Linux 64-bit dengan Docker Engine dan plugin Compose v2, `git`, dan `curl`.
- Minimal 2 vCPU, 4 GB RAM, 20 GB disk (build image, PostgreSQL, backup 7 hari).
- Port 8080 (atau `WEB_PORT`) dapat dijangkau tim dan dosen, atau lewat reverse proxy HTTPS
  (DIG-206). Port PostgreSQL dan API tidak dibuka ke luar.
- Akses SSH untuk GitHub Actions (alamat IP runner GitHub berubah-ubah; bila SSH dibatasi per
  IP, gunakan VPN atau tunnel).

## Menyiapkan server (sekali)

Cara cepat untuk VPS Ubuntu 22.04/24.04 atau Debian 12 yang masih baru: jalankan
`ops/deploy/setup-server.sh` sebagai root (DIG-217).

```bash
curl -fsSLO https://raw.githubusercontent.com/athalino-bakti/DIGITAL_TWIN/main/ops/deploy/setup-server.sh
sudo bash setup-server.sh --start
```

Skrip ini mengerjakan langkah manual di bawah dan bagian *Menghubungkan GitHub Actions* butir 1:
zona waktu WIB, Docker dan Compose v2, swap 2 GB, user `jc`, clone ke `/opt/jc`, `staging.env`
dengan password basis data dan `JWT_SECRET_KEY` acak, firewall (SSH dan `WEB_PORT` saja), jadwal
backup dan uji restore (docs/BACKUP.md), serta kunci SSH untuk GitHub Actions. Di akhir, skrip
mencetak isi variable GitHub yang perlu diisi beserta letak kunci privat untuk secret
`STAGING_SSH_KEY` (kuncinya tidak dicetak ke terminal). `--start` sekaligus menjalankan aplikasi
dan mengisi data sintetis. Skrip aman dijalankan ulang; `staging.env` yang sudah ada tidak ditimpa.
Pengaturan lewat environment: `WEB_PORT`, `SSH_PORT`, `JC_DIR`, `REPO_URL`, `SWAP_SIZE`, dan
`OPEN_HTTPS=1` untuk membuka port 80 dan 443 saat HTTPS dipasang (DIG-206), serta `SYNTHETIC_ARGS`
untuk argumen `synthetic.load` saat `--start` (bawaan `--with-trello`), misalnya
`sudo SYNTHETIC_ARGS="--seed 7 --as-of 2026-12-18 --with-trello" bash setup-server.sh --start`.
Port SSH yang benar-benar dipakai `sshd` ikut dibuka di firewall walaupun berbeda dari `SSH_PORT`.
Bila skrip dijalankan ulang dengan `WEB_PORT` atau `SSH_PORT` lain, aturan `ufw` lama tidak
dihapus dan `staging.env` tidak diperbarui; ubah keduanya manual (`ufw delete allow <port>/tcp`).

Langkah manualnya:

```bash
sudo useradd --create-home --groups docker jc
sudo mkdir -p /opt/jc && sudo chown jc:jc /opt/jc
sudo -u jc git clone https://github.com/athalino-bakti/DIGITAL_TWIN.git /opt/jc
cd /opt/jc && sudo -u jc cp staging.env.example staging.env   # lalu isi nilainya
```

Repository privat: tambahkan *deploy key* hanya-baca di pengaturan repository dan clone lewat SSH.

Jalankan pertama kali dan isi data sintetis:

```bash
cd /opt/jc
docker compose -f compose.prod.yaml --env-file staging.env up -d --build
docker compose -f compose.prod.yaml --env-file staging.env exec api python -m synthetic.load --with-trello
```

`synthetic.load` hanya mengisi basis data yang D-01 sampai D-11-nya masih kosong, menolak
`APP_ENV=production`, dan memasukkan semua tabel dalam satu transaksi. Hasilnya sama dengan
`python -m synthetic` seed 42 per 6 November 2026: 5 proyek, 13 anggota, 136 task, dan
seterusnya. `--with-trello` ikut memasukkan riwayat Trello sintetis ke staging, memetakan list
papan, memetakan member papan ke anggota tim (`resource_alias`), lalu membangun ulang event log,
sehingga tab Process Map berisi data dan `org:resource` di event log terisi. Bila final sources
sudah dimuat tanpa opsi itu, jalankan `python -m synthetic.load --trello-only` dengan `--seed` dan
`--as-of` yang sama. Perintah ini aman diulang: riwayat, pemetaan list, dan alias yang sudah ada
tidak diduplikasi atau ditimpa, jadi staging lama cukup menjalankannya sekali lagi untuk mengisi
alias.

Untuk uji yang mencakup UAT-06, UAT-07, atau UAT-10, tambahkan `--uat` (DIG-250), misalnya
`python -m synthetic.load --trello-only --uat --seed 7 --as-of 2026-12-18` untuk staging yang sudah
terisi. Opsi ini membiarkan satu member papan dan list "QA" belum terpetakan (pemetaan yang sudah
diubah orang tidak disentuh), memuat riwayat commit sintetis ke staging TeamGit, dan mencetak ID
anggota untuk akun `uat_anggota`. Jangan jalankan selama pengguna PuTI masih mengisi form UAT,
karena form itu tidak memuat ketiga skenario tersebut. Sesudahnya, `--trello-only` tanpa `--uat`
mengembalikan alias dan pemetaan list QA. Cadangan basis data untuk baseline final dibuat dari
keadaan tanpa `--uat`.

Untuk UAT atau demo, pilih tanggal acuan dekat tanggal pelaksanaan supaya ada proyek aktif dan
task yang terlambat, misalnya `--seed 7 --as-of 2026-12-18` (2 proyek aktif, 14 task lewat
jadwal). Seed 42 per 6 November dipakai sebagai acuan tes. Akun login dibuat lewat menu Kelola
user, atau `create_user` dan `set_roles` untuk Admin IT pertama (docs/DEPLOYMENT.md).

Bila server disiapkan manual, pasang juga jadwal backup sesuai docs/BACKUP.md; `setup-server.sh`
sudah memasangnya ke `/etc/cron.d/jc-backup`.

## Menghubungkan GitHub Actions

1. Di server, buat kunci SSH khusus deploy dan izinkan untuk user `jc`:

   ```bash
   sudo -u jc ssh-keygen -t ed25519 -N "" -f /home/jc/.ssh/github_deploy
   sudo -u jc sh -c 'cat /home/jc/.ssh/github_deploy.pub >> /home/jc/.ssh/authorized_keys'
   ```

2. Di GitHub: **Settings → Environments → New environment** bernama `staging`, lalu isi:

   | Jenis | Nama | Isi |
   | --- | --- | --- |
   | Secret | `STAGING_SSH_KEY` | Isi `/home/jc/.ssh/github_deploy` (kunci privat) |
   | Secret | `STAGING_SSH_KNOWN_HOSTS` | Hasil `ssh-keyscan -p <port> <host>` yang sudah dicocokkan dengan sidik jari server |
   | Variable | `STAGING_HOST` | Alamat server |
   | Variable | `STAGING_USER` | `jc` (bawaan) |
   | Variable | `STAGING_SSH_PORT` | `22` (bawaan) |
   | Variable | `STAGING_PATH` | `/opt/jc` (bawaan) |
   | Variable | `STAGING_URL` | Alamat staging yang dibuka tim, misalnya `https://staging.example` |

   `STAGING_HOST` boleh diisi di tingkat repository atau environment. Selama kosong, workflow
   hanya mencatat bahwa deploy dilewati dan tetap hijau.

3. Hapus kunci privat dari server setelah disalin ke GitHub:
   `sudo -u jc rm /home/jc/.ssh/github_deploy`.

4. Supaya deploy otomatis bisa ditahan, misalnya saat demo atau sesi review bersama PuTI:
   di environment `staging`, aktifkan **Required reviewers** dan pilih anggota tim. Setiap
   deploy lalu menunggu persetujuan di tab Actions; tanpa persetujuan, staging tetap di versi
   lama. Matikan lagi setelah demo bila deploy ingin kembali langsung jalan.

## Domain dan HTTPS

Sertifikat Let's Encrypt diterbitkan untuk nama domain, jadi HTTPS dipasang setelah domain ada.
Reverse proxy Caddy (`ops/caddy/Caddyfile`, service `proxy` dengan profil `https` di
`compose.prod.yaml`) meminta dan memperpanjang sertifikat sendiri, mengalihkan HTTP ke HTTPS dan
`www` ke domain utama, lalu meneruskan request ke nginx.

1. Buat A record `@` dan `www` di pengelola DNS domain ke IP server, lalu pastikan sudah
   terbaca: `nslookup <domain> 8.8.8.8`.
2. Di server, jalankan ulang skrip persiapan dengan domainnya. Skrip menyimpan `SITE_DOMAIN` ke
   `staging.env`, membuka port 80 dan 443 di firewall, lalu menjalankan ulang container
   bersama proxy:

   ```bash
   curl -fsSLO https://raw.githubusercontent.com/athalino-bakti/DIGITAL_TWIN/main/ops/deploy/setup-server.sh
   sudo SITE_DOMAIN=<domain> bash setup-server.sh --start
   ```

   Data yang sudah ada tidak dimuat ulang. Bila penyedia VPS punya firewall sendiri di panelnya,
   buka juga port 80 dan 443 di sana.
3. Ganti variable `STAGING_URL` di GitHub menjadi `https://<domain>`.
4. Setelah HTTPS berjalan beberapa hari tanpa masalah, isi
   `STRICT_TRANSPORT_SECURITY=max-age=31536000` di `staging.env` lalu deploy ulang. Browser
   kemudian menolak HTTP ke domain itu selama setahun, jadi jangan diisi sebelum HTTPS stabil.

Sertifikat disimpan di volume `caddy_data`, sehingga tidak diminta ulang setiap deploy. Selama
`SITE_DOMAIN` terisi, `deploy.sh` ikut menjalankan profil `https`. Port web (`WEB_PORT`) tetap
terbuka untuk akses lewat IP dan untuk pemeriksaan kesehatan saat deploy.

nginx hanya mempercayai `X-Forwarded-For` dari alamat tetap proxy (`172.30.0.250`), sehingga
batas login per IP tetap dihitung per klien dan tidak bisa dipalsukan lewat port web.

## Alur deploy

1. PR di-merge ke `main`; workflow `CI` berjalan.
2. Bila CI lulus, workflow `Deploy staging` masuk ke server lewat SSH dan menjalankan
   `ops/deploy/deploy.sh <commit>`.
3. Skrip mengambil commit itu, membuat backup (bila service backup sudah ada), menjalankan
   `docker compose up -d --build` (migrasi berjalan lebih dulu lewat container `migrate`), lalu
   menunggu `GET /api/v1/health/ready` sampai 2 menit. Commit yang aktif dicatat di `.deployed`.
4. Bila API tidak siap, workflow gagal dan log container ditampilkan.

Deploy manual: tab **Actions → Deploy staging → Run workflow**, atau di server
`sh ops/deploy/deploy.sh <commit>`.

Kembali ke versi sebelumnya: `sh ops/deploy/deploy.sh <commit lama>`. Migrasi tidak diturunkan
otomatis; bila commit lama memakai skema yang lebih lama, pulihkan backup sebelum deploy
(docs/BACKUP.md).
