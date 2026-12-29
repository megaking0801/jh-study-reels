#!/bin/sh
# 把後台裝到主機（Ubuntu，和全對學習網站同一台）。用自己的使用者、自己的服務，不碰 quiz 的任何檔案和服務。
# 用法：sudo DOMAIN=後台網址 ADMIN_EMAIL=你的Google信箱 ADMIN_REPOS=帳號/repo sh admin/deploy/install.sh
# 金鑰會在執行時問，輸入時畫面不顯示，只存在 /etc/admin-site（權限 600）。可以重複跑；已經填過的金鑰直接按 Enter 就沿用。
set -eu
: "${DOMAIN:?少了 DOMAIN}" "${ADMIN_EMAIL:?少了 ADMIN_EMAIL}" "${ADMIN_REPOS:?少了 ADMIN_REPOS}"
V=v7.15.6; SUM=91b3e86d9c2de679a516e6696704e3fd1acf67e8b8f7be77b618f086f72fb1f0
SRC=$(cd "$(dirname "$0")/.." && pwd); E=/etc/admin-site
[ "$(id -u)" = 0 ] || { echo "要用 sudo 跑" >&2; exit 1; }
[ "$(uname -m)" = x86_64 ] || { echo "只準備了 x86_64 主機的版本" >&2; exit 1; }
command -v nginx >/dev/null && command -v certbot >/dev/null || { echo "這台沒有 nginx 或 certbot，先停" >&2; exit 1; }
id admin-site >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin admin-site
install -d -m 755 /opt/admin-site; install -d -m 700 "$E"; install -d -o admin-site -g admin-site -m 700 /var/lib/admin-site
install -m 644 "$SRC/index.html" "$SRC/build_data.py" "$SRC/server.py" "$SRC/manual.json" /opt/admin-site/

T=$(mktemp -d); trap 'rm -rf "$T"; stty echo 2>/dev/null || true' EXIT; trap 'exit 1' INT TERM
curl -fsSL -o "$T/o.tgz" "https://github.com/oauth2-proxy/oauth2-proxy/releases/download/$V/oauth2-proxy-$V.linux-amd64.tar.gz"
echo "$SUM  $T/o.tgz" | sha256sum -c - >/dev/null || { echo "oauth2-proxy 檔案和官方雜湊不符，停" >&2; exit 1; }
tar xzf "$T/o.tgz" -C "$T"; install -m 755 "$T/oauth2-proxy-$V.linux-amd64/oauth2-proxy" /opt/admin-site/oauth2-proxy

old() { [ -f "$2" ] && sed -n "s/^$1=//p" "$2" || true; }
ask() { # 名稱 檔案 說明 格式。提示用英文，因為 Lightsail 的終端機顯示不出中文；貼錯會請人重貼
  o=$(old "$1" "$2"); k=0
  while :; do
    printf '\n>>> Paste %s%s, then press Enter: ' "$3" "${o:+ (or just Enter to keep the old one)}" >&2
    stty -echo 2>/dev/null || true; IFS= read -r n || k=9; stty echo 2>/dev/null || true; echo >&2
    v=$(printf '%s' "${n:-$o}" | tr -d ' \t\r'); n=
    if printf '%s' "$v" | grep -Eq "$4"; then echo "    OK, ${#v} characters received" >&2; printf '%s' "$v"; return; fi
    echo "    Not a $3 (${#v} characters received). Copy it again and paste once." >&2
    k=$((k+1)); [ $k -lt 9 ] || exit 1
  done; }
umask 077
ID=$(ask OAUTH2_PROXY_CLIENT_ID "$E/auth.env" "1/3 Google Client ID" '^[0-9]+-[A-Za-z0-9_]+\.apps\.googleusercontent\.com$'); CS=$(ask OAUTH2_PROXY_CLIENT_SECRET "$E/auth.env" "2/3 Google Client Secret" '^GOCSPX-[A-Za-z0-9_-]+$'); GT=$(ask GITHUB_TOKEN "$E/server.env" "3/3 GitHub token" '^github_pat_[A-Za-z0-9_]+$')
PS=$(old PROXY_SECRET "$E/server.env"); PS=${PS:-$(openssl rand -hex 24)}; CK=$(old OAUTH2_PROXY_COOKIE_SECRET "$E/auth.env"); CK=${CK:-$(openssl rand -hex 16)}
printf 'OAUTH2_PROXY_CLIENT_ID=%s\nOAUTH2_PROXY_CLIENT_SECRET=%s\nOAUTH2_PROXY_COOKIE_SECRET=%s\nOAUTH2_PROXY_BASIC_AUTH_PASSWORD=%s\n' "$ID" "$CS" "$CK" "$PS" > "$E/auth.env"
printf 'GITHUB_TOKEN=%s\nPROXY_SECRET=%s\nADMIN_EMAIL=%s\nADMIN_REPOS=%s\nADMIN_ORIGIN=https://%s\nSTATE_DIR=/var/lib/admin-site\nPYTHONDONTWRITEBYTECODE=1\n' "$GT" "$PS" "$ADMIN_EMAIL" "$ADMIN_REPOS" "$DOMAIN" > "$E/server.env"
printf '%s\n' "$ADMIN_EMAIL" > /opt/admin-site/emails; chown root:admin-site /opt/admin-site/emails; chmod 640 /opt/admin-site/emails
sed "s|後台網址|$DOMAIN|" "$SRC/deploy/oauth2-proxy.cfg" > /opt/admin-site/oauth2-proxy.cfg; chmod 644 /opt/admin-site/oauth2-proxy.cfg

unit() { # 名稱 環境檔 指令
cat > "/etc/systemd/system/$1.service" <<U
[Unit]
Description=$1
After=network-online.target
[Service]
User=admin-site
EnvironmentFile=$2
WorkingDirectory=/opt/admin-site
ExecStart=$3
Restart=always
RestartSec=5
MemoryMax=150M
CPUWeight=20
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/var/lib/admin-site
[Install]
WantedBy=multi-user.target
U
chmod 644 "/etc/systemd/system/$1.service"; }
unit admin-site "$E/server.env" "/usr/bin/python3 /opt/admin-site/server.py"
unit admin-site-auth "$E/auth.env" "/opt/admin-site/oauth2-proxy --config /opt/admin-site/oauth2-proxy.cfg"
systemctl daemon-reload; systemctl enable admin-site admin-site-auth; systemctl restart admin-site admin-site-auth

N=/etc/nginx/sites-available/admin-site
if [ ! -f "$N" ]; then
cat > "$N" <<X
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN;
    client_max_body_size 64k;
    access_log off;
    location / {
        proxy_pass http://127.0.0.1:8790;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$remote_addr;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_buffer_size 16k;
        proxy_buffers 4 16k;
        proxy_read_timeout 60s;
    }
}
X
chmod 644 "$N"; fi
ln -sf "$N" /etc/nginx/sites-enabled/admin-site
nginx -t || { rm -f /etc/nginx/sites-enabled/admin-site; echo "nginx 設定有錯，已拿掉後台那份，原網站不受影響" >&2; exit 1; }
systemctl reload nginx
certbot --nginx -n --redirect -d "$DOMAIN"
sleep 2; systemctl is-active admin-site admin-site-auth
echo "好了：https://$DOMAIN"
