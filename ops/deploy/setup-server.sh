#!/usr/bin/env bash
# Persiapan server staging J&C sekali jalan (DIG-217). Mengerjakan langkah "Menyiapkan server"
# dan "Menghubungkan GitHub Actions" di docs/STAGING.md, serta jadwal backup docs/BACKUP.md.
#
# Untuk VPS Ubuntu 22.04/24.04 atau Debian 12 yang masih baru, dijalankan sebagai root:
#   curl -fsSLO https://raw.githubusercontent.com/athalino-bakti/DIGITAL_TWIN/main/ops/deploy/setup-server.sh
#   sudo bash setup-server.sh            # siapkan server saja
#   sudo bash setup-server.sh --start    # sekaligus jalankan aplikasi dan isi data sintetis
#
# Aman dijalankan ulang: langkah yang sudah beres dilewati, dan staging.env yang sudah ada tidak
# ditimpa. Pengaturan lewat variabel environment (nilai bawaan di bawah), misalnya
#   sudo WEB_PORT=80 SSH_PORT=2222 bash setup-server.sh
#   sudo SITE_DOMAIN=staging.contoh.id bash setup-server.sh --start   # domain dan HTTPS (DIG-206)
set -euo pipefail

REPO_URL=${REPO_URL:-https://github.com/athalino-bakti/DIGITAL_TWIN.git}
JC_USER=${JC_USER:-jc}
JC_DIR=${JC_DIR:-/opt/jc}
WEB_PORT=${WEB_PORT:-8080}
SSH_PORT_GIVEN=${SSH_PORT:+1}
SSH_PORT=${SSH_PORT:-22}
SERVER_TZ=${SERVER_TZ:-Asia/Jakarta}
SWAP_SIZE=${SWAP_SIZE:-2G}
# Argumen synthetic.load saat --start; --with-trello mengisi riwayat Trello untuk Process Map.
SYNTHETIC_ARGS=${SYNTHETIC_ARGS:---with-trello}
OPEN_HTTPS=${OPEN_HTTPS:-0}
# Domain staging tanpa https:// (DIG-206). Bila diisi, disimpan ke staging.env, port 80 dan 443
# dibuka, dan reverse proxy Caddy ikut dijalankan (profil https di compose.prod.yaml).
SITE_DOMAIN=${SITE_DOMAIN:-}
SITE_DOMAIN=${SITE_DOMAIN#https://}
SITE_DOMAIN=${SITE_DOMAIN#http://}
SITE_DOMAIN=${SITE_DOMAIN%/}
[ -z "$SITE_DOMAIN" ] || OPEN_HTTPS=1

START=0
for arg in "$@"; do
  case "$arg" in
    --start) START=1 ;;
    -h | --help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "opsi tidak dikenal: $arg (lihat --help)" >&2; exit 2 ;;
  esac
done

step() { printf '\n== %s\n' "$*"; }
skip() { printf '   sudah ada, dilewati: %s\n' "$*"; }
as_jc() { sudo -u "$JC_USER" -H "$@"; }

[ "$(id -u)" -eq 0 ] || { echo "jalankan sebagai root: sudo bash $0" >&2; exit 1; }
command -v apt-get >/dev/null || { echo "skrip ini untuk Ubuntu/Debian (apt-get tidak ada)" >&2; exit 1; }

mem_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
disk_gb=$(df -BG --output=avail / | tail -1 | tr -dc '0-9')
cpus=$(nproc)
echo "Server: ${cpus} vCPU, ${mem_mb} MB RAM, ${disk_gb} GB disk kosong"
if [ "$cpus" -lt 2 ] || [ "$mem_mb" -lt 3500 ] || [ "$disk_gb" -lt 15 ]; then
  echo "PERINGATAN: di bawah kebutuhan docs/STAGING.md (2 vCPU, 4 GB RAM, 20 GB disk)." >&2
  echo "Build image bisa gagal atau lambat; lanjut dalam 10 detik, Ctrl+C untuk batal." >&2
  sleep 10
fi

step "Zona waktu $SERVER_TZ (jadwal backup memakai WIB)"
timedatectl set-timezone "$SERVER_TZ"

step "Paket dasar"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl git ufw cron openssl >/dev/null

step "Docker Engine dan Compose v2"
if docker compose version >/dev/null 2>&1; then
  skip "$(docker --version)"
else
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker >/dev/null

step "Swap $SWAP_SIZE (cadangan memori saat build image)"
if swapon --noheadings --show | grep -q .; then
  skip "swap aktif"
else
  # fallocate tidak didukung semua filesystem (misalnya btrfs); dd sebagai cadangan.
  if ! fallocate -l "$SWAP_SIZE" /swapfile 2>/dev/null; then
    rm -f /swapfile
    dd if=/dev/zero of=/swapfile bs=1M count="$(numfmt --from=iec "$SWAP_SIZE" | awk '{print int($1/1048576)}')" status=none
  fi
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

step "User $JC_USER (grup docker)"
if id "$JC_USER" >/dev/null 2>&1; then
  skip "user $JC_USER"
else
  useradd --create-home --shell /bin/bash "$JC_USER"
fi
usermod -aG docker "$JC_USER"
install -d -m 700 -o "$JC_USER" -g "$JC_USER" "/home/$JC_USER/.ssh"
touch "/home/$JC_USER/.ssh/authorized_keys"
chown "$JC_USER:$JC_USER" "/home/$JC_USER/.ssh/authorized_keys"
chmod 600 "/home/$JC_USER/.ssh/authorized_keys"

step "Repository di $JC_DIR"
if [ -d "$JC_DIR/.git" ]; then
  skip "$JC_DIR"
else
  install -d -o "$JC_USER" -g "$JC_USER" "$JC_DIR"
  as_jc git clone --quiet "$REPO_URL" "$JC_DIR"
fi

step "staging.env"
env_file="$JC_DIR/staging.env"
if [ -f "$env_file" ]; then
  skip "$env_file (tidak ditimpa)"
else
  # Hex saja, supaya aman disisipkan ke DATABASE_URL (tanpa @ : / ? #).
  pg_pass=$(openssl rand -hex 24)
  jwt_key=$(openssl rand -hex 32)
  sed -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$pg_pass/" \
    -e "s/^JWT_SECRET_KEY=.*/JWT_SECRET_KEY=$jwt_key/" \
    -e "s/^WEB_PORT=.*/WEB_PORT=$WEB_PORT/" \
    "$JC_DIR/staging.env.example" > "$env_file"
  chown "$JC_USER:$JC_USER" "$env_file"
  chmod 600 "$env_file"
  echo "   dibuat dengan password basis data dan JWT_SECRET_KEY acak"
fi
if [ -n "$SITE_DOMAIN" ]; then
  if grep -q '^SITE_DOMAIN=' "$env_file"; then
    sed -i "s|^SITE_DOMAIN=.*|SITE_DOMAIN=$SITE_DOMAIN|" "$env_file"
  else
    printf 'SITE_DOMAIN=%s\n' "$SITE_DOMAIN" >> "$env_file"
  fi
  echo "   SITE_DOMAIN=$SITE_DOMAIN"
fi

# Port tempat sshd benar-benar mendengar ikut dibuka, supaya sesi SSH tidak terkunci bila
# SSH_PORT tidak diisi padahal sshd memakai port lain.
sshd_ports=$( (sshd -T 2>/dev/null || true) | awk '/^port /{print $2}' | sort -u)
if [ -z "$sshd_ports" ]; then
  if [ -z "$SSH_PORT_GIVEN" ]; then
    echo "GAGAL: port sshd tidak terbaca (sshd -T). Firewall belum diaktifkan." >&2
    echo "Jalankan ulang dengan SSH_PORT diisi port SSH server, misalnya: sudo SSH_PORT=22 bash $0" >&2
    exit 1
  fi
  echo "PERINGATAN: port sshd tidak terbaca; memakai SSH_PORT=$SSH_PORT yang diisi." >&2
  sshd_ports=$SSH_PORT
fi
if ! printf '%s\n' "$sshd_ports" | grep -qx "$SSH_PORT"; then
  echo "PERINGATAN: SSH_PORT=$SSH_PORT, tetapi sshd mendengar di port $(echo "$sshd_ports" | tr '\n' ' ')." >&2
  echo "Port sshd tetap dibuka, dan port itu yang dicetak untuk STAGING_SSH_PORT di akhir." >&2
  SSH_PORT=$(echo "$sshd_ports" | head -1)
fi

ssh_open=$(printf '%s\n%s\n' "$SSH_PORT" "$sshd_ports" | sort -un)
step "Firewall: SSH $(echo "$ssh_open" | tr '\n' ' ')dan web $WEB_PORT"
for port in $ssh_open; do
  ufw allow "$port/tcp" >/dev/null
done
ufw allow "$WEB_PORT/tcp" >/dev/null
if [ "$OPEN_HTTPS" = 1 ]; then
  ufw allow 80/tcp >/dev/null
  ufw allow 443/tcp >/dev/null
fi
ufw --force enable >/dev/null
ufw status | sed 's/^/   /'

step "Jadwal backup harian 02.17 dan uji restore Senin 03.17 (docs/BACKUP.md)"
install -d -o "$JC_USER" -g "$JC_USER" /var/log/jc
compose="docker compose -f compose.prod.yaml --env-file staging.env"
cat > /etc/cron.d/jc-backup <<EOF
# Dibuat ops/deploy/setup-server.sh (DIG-217). Zona waktu server: $SERVER_TZ.
17 2 * * * $JC_USER cd $JC_DIR && $compose run --rm backup >> /var/log/jc/backup.log 2>&1
17 3 * * 1 $JC_USER cd $JC_DIR && $compose run --rm --entrypoint sh backup /ops/verify-restore.sh >> /var/log/jc/backup.log 2>&1
EOF
chmod 644 /etc/cron.d/jc-backup
systemctl enable --now cron >/dev/null

step "Kunci SSH untuk GitHub Actions"
deploy_key="/home/$JC_USER/.ssh/github_deploy"
if grep -q 'github-actions-deploy' "/home/$JC_USER/.ssh/authorized_keys"; then
  skip "kunci deploy sudah terdaftar di authorized_keys"
  deploy_key=""
else
  rm -f "$deploy_key" "$deploy_key.pub"
  as_jc ssh-keygen -q -t ed25519 -N "" -C github-actions-deploy -f "$deploy_key"
  # restrict: tanpa port forwarding, agent forwarding, X11, dan pty; perintah biasa tetap jalan.
  printf 'restrict %s\n' "$(cat "$deploy_key.pub")" >> "/home/$JC_USER/.ssh/authorized_keys"
fi

# Profil https (reverse proxy Caddy, DIG-206) bila SITE_DOMAIN ada di staging.env.
compose_up=$compose
if grep -qE '^SITE_DOMAIN=.+' "$env_file"; then
  compose_up="$compose --profile https"
fi

if [ "$START" = 1 ]; then
  step "Menjalankan aplikasi (build pertama bisa 5 sampai 10 menit)"
  as_jc sh -c "cd $JC_DIR && $compose_up up -d --build"
  i=0
  until curl -fsS -o /dev/null "http://127.0.0.1:$WEB_PORT/api/v1/health/ready"; do
    i=$((i + 1))
    [ "$i" -lt 90 ] || { echo "API belum siap setelah 3 menit; cek: $compose logs api" >&2; exit 1; }
    sleep 2
  done
  echo "   API siap"
  step "Mengisi data sintetis (hanya bila D-01 sampai D-11 masih kosong)"
  load_status=0
  load_err=$(as_jc sh -c "cd $JC_DIR && $compose exec -T api python -m synthetic.load $SYNTHETIC_ARGS" 2>&1 >/dev/null) || load_status=$?
  if [ "$load_status" -eq 0 ]; then
    echo "   data sintetis dimuat"
  elif printf '%s' "$load_err" | grep -q 'sudah berisi data'; then
    echo "   dilewati: basis data sudah berisi data"
  else
    printf '%s\n' "$load_err" >&2
    echo "GAGAL: synthetic.load keluar dengan status $load_status" >&2
    exit "$load_status"
  fi
fi

host_ip=$(curl -fsS --max-time 5 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')
site_domain=$(grep -E '^SITE_DOMAIN=' "$env_file" | cut -d= -f2- || true)
if [ -n "$site_domain" ]; then
  staging_url="https://$site_domain"
else
  staging_url="http://$host_ip:$WEB_PORT  (ganti setelah HTTPS, DIG-206)"
fi

step "Selesai. Isi pengaturan GitHub (Settings > Environments > staging):"
cat <<EOF
   Variable STAGING_HOST            $host_ip
   Variable STAGING_USER            $JC_USER
   Variable STAGING_SSH_PORT        $SSH_PORT
   Variable STAGING_PATH            $JC_DIR
   Variable STAGING_URL             $staging_url
   Secret   STAGING_SSH_KNOWN_HOSTS baris di bawah ini:
EOF
for f in /etc/ssh/ssh_host_*_key.pub; do
  [ -e "$f" ] || continue
  if [ "$SSH_PORT" = 22 ]; then
    printf '%s %s\n' "$host_ip" "$(cut -d' ' -f1,2 "$f")"
  else
    printf '[%s]:%s %s\n' "$host_ip" "$SSH_PORT" "$(cut -d' ' -f1,2 "$f")"
  fi
done
if [ -n "$deploy_key" ]; then
  echo
  # Kunci privat tidak dicetak agar tidak ikut terekam di log (tee, cloud-init). Kunci ini setara
  # akses root karena user deploy ada di grup docker.
  echo "   Secret   STAGING_SSH_KEY         isi berkas $deploy_key (termasuk baris BEGIN dan END)."
  echo "            Tampilkan sekali saat akan disalin: sudo cat $deploy_key"
  echo "            Setelah disalin ke GitHub, hapus dari server: sudo rm $deploy_key"
fi
cat <<EOF

Langkah berikutnya:
  1. Buat akun login per peran (docs/DEPLOYMENT.md), dari $JC_DIR sebagai user $JC_USER:
     $compose exec -it api python -m app.modules.auth.create_user --username <nama> --full-name "<Nama>"
     $compose exec api python -m app.modules.auth.set_roles --username <nama> --role <peran>
  2. Jalankan workflow Actions > Deploy staging > Run workflow untuk menguji deploy dari CI.
EOF
if [ -n "$site_domain" ]; then
  cat <<EOF
  3. Buka https://$site_domain. Sertifikat diminta Caddy saat pertama dijalankan; bila belum
     muncul, cek: cd $JC_DIR && $compose_up logs proxy
     Setelah HTTPS stabil, isi STRICT_TRANSPORT_SECURITY=max-age=31536000 di staging.env.
EOF
else
  echo "  3. Pasang domain dan HTTPS (DIG-206): jalankan ulang skrip dengan SITE_DOMAIN=<domain> dan --start."
fi
