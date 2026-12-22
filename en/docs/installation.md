# Installation from a fresh Debian 13

[Deutsch](../../docs/installation.md) · **English**

This guide sets up a server that delivers the public seals from this repository at `https://www.ppcshop.online/seal/`. The starting point is a freshly installed **Debian 13 "trixie"** with nothing but the base system (only "SSH server" and "standard system utilities" selected during installation).

Related documents: [Installation on an existing server](installation-bestehender-server.md) · [Restart](neustart.md) · [Troubleshooting](fehlersuche.md) · Procedure and daily run: PPCShop `docs/betrieb-siegel.md`.

## Contents

1. [Overview and variants](#1-overview-and-variants)
2. [Requirements](#2-requirements)
3. [Base system (for all variants)](#3-base-system-for-all-variants)
4. [Variant A: nginx](#4-variant-a-nginx)
5. [Variant B: Apache](#5-variant-b-apache)
6. [Variant C: sedat in front, nginx or Apache behind it](#6-variant-c-sedat-in-front-nginx-or-apache-behind-it)
7. [Acceptance test](#7-acceptance-test)
8. [Overview: files, services, ports](#8-overview-files-services-ports)

---

## 1. Overview and variants

```text
GitHub: WPreier/ppcshop-seal  (daily seal run pushes at approx. 02:15)
          │  git fetch + merge --ff-only, every 15 minutes (systemd timer)
          ▼
/opt/ppcshop-seal   (clone, delivered read-only)
          │
          ▼
Web server ──► https://www.ppcshop.online/seal/
```

The web server only delivers static files. It never writes to the repository and has no write access to GitHub. The sync only moves "forward" (`--ff-only`): if someone rewrote the history on GitHub, the server would stay at the old state and the sync would report an error (see [Troubleshooting](fehlersuche.md#6-sync-with-github)).

| Variant | Who holds ports 80/443 | TLS certificate | When to use |
|---|---|---|---|
| **A nginx** | nginx | certbot (HTTP-01) | simplest way, default |
| **B Apache** | Apache | certbot (HTTP-01) | if Apache knowledge/tools already exist on the host |
| **C sedat** | [sedat](https://github.com/WPreier/sedat) (reverse proxy in Rust, PPC) | sedat itself, ACME DNS-01 | target setup according to PPCShop (`stufe-0.md`: page `/seal/` with the first sedat service); sedat does not deliver files, so nginx or Apache runs **only on 127.0.0.1** behind it |

Exactly **one** variant per server. Section 3 is the same for all; after that, only the section of the chosen variant.

Notation: commands with `sudo` run as administrator. Replace `www.ppcshop.online` and `admin@ppc.at` with the real values where they differ.

Directories: everything this guide installs itself is under **`/opt/<name>`** (clone `/opt/ppcshop-seal`, sedat source code `/opt/sedat`); programs are always in **`/usr/local/bin`** (e.g. `/usr/local/bin/sedat`). Configuration, state and logs stay in the usual Debian places (`/etc`, `/var/lib`, `/var/log`).

If something is already running on the server (web server, firewall, other sites), use [Installation on an existing server](installation-bestehender-server.md) instead of this guide.

---

## 2. Requirements

| What | Value / note |
|---|---|
| Server | Debian 13 amd64 or arm64, from 1 vCPU, 1 GB RAM, 10 GB disk. For variant C, at least 2 GB RAM (or swap) and approx. 3 GB of free space when **building** sedat |
| Network | public IPv4 (and preferably IPv6), incoming TCP 22, 80, 443 allowed |
| DNS | `A` (and `AAAA` if applicable) record for `www.ppcshop.online` points to the server **before** the certificate is requested. For variant C also access to the DNS zone (TXT records `_acme-challenge`) |
| Access | console or SSH as `root` or as a user with `sudo` |
| E-mail | address for Let's Encrypt notices (expiry, revocations) |

Check that DNS is correct (from any machine):

```bash
dig +short A www.ppcshop.online
dig +short AAAA www.ppcshop.online
```

---

## 3. Base system (for all variants)

### 3.1 Login and sudo

If a root password was set during installation, `sudo` is not installed. In that case, once as root:

```bash
su -
apt update
apt install -y sudo
adduser ppcshop             # shared admin user (seal server and PPCShop)
usermod -aG sudo ppcshop
exit
```

Then log out and log in again as this user. All further steps run as this user with `sudo`.

### 3.2 Package sources and updates

Debian 13 uses `/etc/apt/sources.list.d/debian.sources` (deb822 format). Check that `trixie`, `trixie-updates` and `trixie-security` with the component `main` (and `non-free-firmware` if needed) are included:

```bash
cat /etc/apt/sources.list.d/debian.sources
```

Expected (in essence):

```text
Types: deb
URIs: https://deb.debian.org/debian
Suites: trixie trixie-updates
Components: main non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg

Types: deb
URIs: https://security.debian.org/debian-security
Suites: trixie-security
Components: main non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
```

If `/etc/apt/sources.list` still contains a CD/DVD entry, comment out that line. Then:

```bash
sudo apt update
sudo apt full-upgrade -y
sudo apt install -y ca-certificates curl git nftables unattended-upgrades \
    apt-listchanges needrestart dnsutils less vim-tiny
```

If a new kernel was installed in the process: `sudo systemctl reboot` (for the procedure see [Restart](neustart.md)).

### 3.3 Hostname, time zone, clock

```bash
sudo hostnamectl set-hostname seal-web
sudo timedatectl set-timezone Europe/Vienna
sudo apt install -y systemd-timesyncd
sudo timedatectl set-ntp true
timedatectl                    # "System clock synchronized: yes"
```

A correct clock is mandatory: TLS certificates and the times in the logs depend on it.

### 3.4 Securing SSH

First deposit your own public SSH key (from your own machine):

```bash
ssh-copy-id ppcshop@<server>
```

Check in a **second** session that logging in with the key works. Only then:

```bash
sudo tee /etc/ssh/sshd_config.d/10-haertung.conf >/dev/null <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
X11Forwarding no
EOF
sudo sshd -t && sudo systemctl reload ssh
```

Keep the existing session open until a new login has succeeded.

### 3.5 Automatic security updates

```bash
sudo dpkg-reconfigure -plow unattended-upgrades    # choose "Yes"
systemctl list-timers apt-daily-upgrade.timer
```

After updates, `needrestart` restarts affected services or reports when a reboot of the machine is needed.

### 3.6 Firewall (nftables)

Rules for all variants: SSH (rate-limited), HTTP and HTTPS.

```bash
sudo tee /etc/nftables.conf >/dev/null <<'EOF'
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;
        ct state established,related accept
        ct state invalid drop
        iif "lo" accept
        meta l4proto { icmp, ipv6-icmp } accept
        tcp dport 22 ct state new limit rate 15/minute accept
        tcp dport { 80, 443 } accept
        # udp dport 443 accept   # only variant C with HTTP/3 (experimental.h3)
    }
    chain forward {
        type filter hook forward priority filter; policy drop;
    }
    chain output {
        type filter hook output priority filter; policy accept;
    }
}
EOF
sudo nft -c -f /etc/nftables.conf          # check only
sudo systemctl enable --now nftables
sudo nft list ruleset
```

Important: keep the SSH session open and test in a second session whether you can still get in. If the server is hosted by a provider with its own firewall (cloud security group), open the same ports there.

### 3.7 Fetching the seal repository

A dedicated system user `seal-sync` owns the clone; the web server only reads.

```bash
sudo useradd --system --home-dir /opt/ppcshop-seal --no-create-home \
    --shell /usr/sbin/nologin seal-sync
sudo install -d -o seal-sync -g seal-sync -m 0755 /opt/ppcshop-seal
sudo -u seal-sync git clone https://github.com/WPreier/ppcshop-seal.git /opt/ppcshop-seal
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
```

The repository is public; no key is needed for reading. Files are then `0644`, folders `0755`, so the web server can read them.

### 3.8 Sync with GitHub (systemd timer)

```bash
sudo tee /etc/systemd/system/ppcshop-seal-abgleich.service >/dev/null <<'EOF'
[Unit]
Description=ppcshop-seal: neue Siegel von GitHub holen
Documentation=https://github.com/WPreier/ppcshop-seal/blob/main/docs/installation.md
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=seal-sync
Group=seal-sync
WorkingDirectory=/opt/ppcshop-seal
ExecStart=/usr/bin/git fetch --quiet origin main
ExecStart=/usr/bin/git merge --ff-only --quiet origin/main
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/opt/ppcshop-seal
EOF

sudo tee /etc/systemd/system/ppcshop-seal-abgleich.timer >/dev/null <<'EOF'
[Unit]
Description=ppcshop-seal: Abgleich alle 15 Minuten

[Timer]
OnBootSec=2min
OnCalendar=*:0/15
RandomizedDelaySec=60
Persistent=true

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now ppcshop-seal-abgleich.timer
sudo systemctl start ppcshop-seal-abgleich.service
systemctl status ppcshop-seal-abgleich.service --no-pager
systemctl list-timers ppcshop-seal-abgleich.timer
```

The daily seal run pushes at about 02:15 Vienna time; at most 15 minutes later the new seal is on the server.

**Now continue with exactly one variant: [A nginx](#4-variant-a-nginx), [B Apache](#5-variant-b-apache) or [C sedat](#6-variant-c-sedat-in-front-nginx-or-apache-behind-it).**

---

## 4. Variant A: nginx

### 4.1 Installing

```bash
sudo apt install -y nginx
sudo rm -f /etc/nginx/sites-enabled/default
sudo tee /etc/nginx/conf.d/00-haertung.conf >/dev/null <<'EOF'
server_tokens off;
EOF
```

### 4.2 Setting up the site

```bash
sudo tee /etc/nginx/sites-available/ppcshop-seal >/dev/null <<'EOF'
# ppcshop-seal: static seals under /seal/
# seals and timestamps never change -> cache for a long time; always revalidate index.html.
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}

server {
    listen 80;
    listen [::]:80;
    server_name www.ppcshop.online;

    # never deliver hidden files (.git, .gitattributes, ...)
    location ~ /\. {
        return 404;
    }

    location = / {
        return 302 /seal/;
    }

    location = /seal {
        return 301 /seal/;
    }

    location /seal/ {
        alias /opt/ppcshop-seal/;
        index index.html;
        autoindex off;

        types {
            text/html                     html;
            application/json              json;
            application/timestamp-reply   tsr;
            text/plain                    md txt;
        }
        default_type application/octet-stream;
        charset utf-8;
        charset_types application/json text/plain;

        add_header Cache-Control $seal_cache always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
        add_header Content-Security-Policy "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" always;
    }

    access_log /var/log/nginx/ppcshop-seal.access.log;
    error_log  /var/log/nginx/ppcshop-seal.error.log;
}
EOF
sudo ln -s /etc/nginx/sites-available/ppcshop-seal /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Check (still without TLS):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md
curl -s  -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/.git/config   # 404
```

Note: as long as the shop does not produce any seals yet (stage 0), there is no `index.html`; `/seal/` then responds with **403** (no index, `autoindex off`). This is expected.

### 4.3 TLS with Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
```

certbot adds a `listen 443 ssl` block to the site and redirects HTTP to HTTPS. Renewal is handled by `certbot.timer`:

```bash
systemctl list-timers certbot.timer
sudo certbot renew --dry-run
```

### 4.4 HTTP/2 and HSTS (after TLS works)

In `/etc/nginx/sites-available/ppcshop-seal`, add to the `server` block with `listen 443 ssl` created by certbot:

```nginx
    http2 on;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

Caution: because `location /seal/` sets its own `add_header`, headers from the `server` block do not apply there. Therefore **also** add the HSTS line in `location /seal/`. Then:

```bash
sudo nginx -t && sudo systemctl reload nginx
curl -sI https://www.ppcshop.online/seal/README.md
```

Continue with [7. Acceptance test](#7-acceptance-test).

---

## 5. Variant B: Apache

### 5.1 Installing

```bash
sudo apt install -y apache2
sudo a2enmod headers alias
sudo a2dissite 000-default
sudo sed -i 's/^ServerTokens .*/ServerTokens Prod/; s/^ServerSignature .*/ServerSignature Off/' \
    /etc/apache2/conf-available/security.conf
```

### 5.2 Setting up the site

```bash
sudo tee /etc/apache2/sites-available/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: static seals under /seal/
<VirtualHost *:80>
    ServerName www.ppcshop.online
    DocumentRoot /var/www/html

    RedirectMatch 302 ^/$ /seal/
    RedirectMatch 301 ^/seal$ /seal/
    # never deliver hidden files (.git, .gitattributes, ...)
    RedirectMatch 404 "/\.(?!well-known/)"

    Alias /seal/ /opt/ppcshop-seal/
    <Directory /opt/ppcshop-seal>
        Options -Indexes -FollowSymLinks
        AllowOverride None
        Require all granted
        DirectoryIndex index.html

        AddType application/json .json
        AddType application/timestamp-reply .tsr
        AddType text/plain .md
        AddDefaultCharset utf-8

        Header always set X-Content-Type-Options "nosniff"
        Header always set Referrer-Policy "strict-origin-when-cross-origin"
        Header always set Content-Security-Policy "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        Header set Cache-Control "no-cache"
        <FilesMatch "\.(json|tsr)$">
            # seals and timestamps never change
            Header set Cache-Control "public, max-age=31536000, immutable"
        </FilesMatch>
    </Directory>

    ErrorLog  ${APACHE_LOG_DIR}/ppcshop-seal.error.log
    CustomLog ${APACHE_LOG_DIR}/ppcshop-seal.access.log combined
</VirtualHost>
EOF
sudo a2ensite ppcshop-seal
sudo apachectl configtest && sudo systemctl reload apache2
```

Check (still without TLS):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md
curl -s  -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/.git/config   # 404
```

As long as there is no `index.html` (stage 0), `/seal/` responds with **403**. This is expected.

### 5.3 TLS with Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-apache
sudo certbot --apache -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
systemctl list-timers certbot.timer
sudo certbot renew --dry-run
```

certbot creates `/etc/apache2/sites-available/ppcshop-seal-le-ssl.conf` and redirects HTTP to HTTPS.

### 5.4 HTTP/2 and HSTS (after TLS works)

```bash
sudo a2enmod http2
```

In `/etc/apache2/sites-available/ppcshop-seal-le-ssl.conf`, add inside `<VirtualHost *:443>`:

```apache
    Protocols h2 http/1.1
    Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
```

```bash
sudo apachectl configtest && sudo systemctl reload apache2
curl -sI https://www.ppcshop.online/seal/README.md
```

HTTP/2 needs the MPM `event` (Debian default as long as no mod_php is installed): `apachectl -V | grep -i mpm`.

Continue with [7. Acceptance test](#7-acceptance-test).

---

## 6. Variant C: sedat in front, nginx or Apache behind it

```text
Internet ──TCP 443/80──► sedat (TLS, ACME DNS-01, limits, bans, security headers)
                           │ PROXY Protocol v2, http://127.0.0.1:9080
                           ▼
                         nginx (or Apache) only on 127.0.0.1:9080 ──► /opt/ppcshop-seal
```

sedat is a reverse proxy and does not deliver files itself. A lean nginx (6.1a) **or** Apache (6.1b) therefore runs on the loopback address only. By default, sedat prepends a PROXY protocol v2 header with the real client address; the backend must expect it (otherwise see [Troubleshooting](fehlersuche.md#8-variant-c-sedat)).

Source for all sedat details: repository [WPreier/sedat](https://github.com/WPreier/sedat), `docs/INSTALL.md`, `docs/OPERATIONS.md`, `docs/ACME_DNS01.md` (as of 0.2.17).

### 6.1a Backend nginx (recommended)

```bash
sudo apt install -y nginx
sudo rm -f /etc/nginx/sites-enabled/default          # otherwise nginx occupies port 80
echo 'server_tokens off;' | sudo tee /etc/nginx/conf.d/00-haertung.conf >/dev/null

sudo tee /etc/nginx/sites-available/ppcshop-seal >/dev/null <<'EOF'
# backend for sedat: loopback only, PROXY protocol v2 from sedat
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}

server {
    listen 127.0.0.1:9080 proxy_protocol;
    server_name www.ppcshop.online;

    set_real_ip_from 127.0.0.1;
    real_ip_header proxy_protocol;

    location ~ /\. { return 404; }
    location = /     { return 302 /seal/; }
    location = /seal { return 301 /seal/; }

    location /seal/ {
        alias /opt/ppcshop-seal/;
        index index.html;
        autoindex off;
        types {
            text/html                     html;
            application/json              json;
            application/timestamp-reply   tsr;
            text/plain                    md txt;
        }
        default_type application/octet-stream;
        charset utf-8;
        charset_types application/json text/plain;
        # sedat sets the security headers ([security_headers]); cache only here
        add_header Cache-Control $seal_cache always;
    }

    access_log /var/log/nginx/ppcshop-seal.access.log;
    error_log  /var/log/nginx/ppcshop-seal.error.log;
}
EOF
sudo ln -s /etc/nginx/sites-available/ppcshop-seal /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo ss -tlnp | grep -E ':(80|443|9080)\b'           # only 127.0.0.1:9080 from nginx
```

### 6.1b Backend Apache (instead of 6.1a)

```bash
sudo apt install -y apache2
sudo a2enmod headers alias remoteip
sudo a2dissite 000-default
sudo sed -i 's/^ServerTokens .*/ServerTokens Prod/; s/^ServerSignature .*/ServerSignature Off/' \
    /etc/apache2/conf-available/security.conf
# Apache only on loopback 9080 (not 80/443)
printf 'Listen 127.0.0.1:9080\n' | sudo tee /etc/apache2/ports.conf >/dev/null

sudo tee /etc/apache2/sites-available/ppcshop-seal.conf >/dev/null <<'EOF'
<VirtualHost 127.0.0.1:9080>
    ServerName www.ppcshop.online
    DocumentRoot /var/www/html
    RemoteIPProxyProtocol On

    RedirectMatch 302 ^/$ /seal/
    RedirectMatch 301 ^/seal$ /seal/
    RedirectMatch 404 "/\.(?!well-known/)"

    Alias /seal/ /opt/ppcshop-seal/
    <Directory /opt/ppcshop-seal>
        Options -Indexes -FollowSymLinks
        AllowOverride None
        Require all granted
        DirectoryIndex index.html
        AddType application/json .json
        AddType application/timestamp-reply .tsr
        AddType text/plain .md
        AddDefaultCharset utf-8
        Header set Cache-Control "no-cache"
        <FilesMatch "\.(json|tsr)$">
            Header set Cache-Control "public, max-age=31536000, immutable"
        </FilesMatch>
    </Directory>

    ErrorLog  ${APACHE_LOG_DIR}/ppcshop-seal.error.log
    CustomLog ${APACHE_LOG_DIR}/ppcshop-seal.access.log combined
</VirtualHost>
EOF
sudo a2ensite ppcshop-seal
sudo apachectl configtest && sudo systemctl restart apache2
sudo ss -tlnp | grep -E ':(80|443|9080)\b'           # only 127.0.0.1:9080 from apache2
```

With the PROXY protocol, the backend can no longer be tested directly with plain `curl` (it expects the PROXY header). Test through sedat (6.6). For a direct test: `curl --haproxy-protocol -H 'Host: www.ppcshop.online' http://127.0.0.1:9080/seal/README.md` (curl sends PROXY v1, nginx and Apache understand both versions).

### 6.2 Build tools

sedat is not (yet) available as a Debian package and has no release tags; it is built from source. According to sedat's `Cargo.toml` it needs Rust 1.75 or later; as in sedat `docs/INSTALL.md`, install it via **rustup** (current stable Rust), as a normal user, not as root.

```bash
sudo apt install -y build-essential cmake pkg-config git curl ca-certificates socat
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

The TLS library aws-lc-rs needs `cmake` for building (as in sedat's `deploy/Dockerfile`). `socat` is for the admin socket.

### 6.3 Building and testing

```bash
sudo install -d -o "$USER" -g "$USER" /opt/sedat
git clone https://github.com/WPreier/sedat.git /opt/sedat
cd /opt/sedat
git log --oneline -1          # note the state you built (there are no tags)
cargo test
cargo build --release
./target/release/sedat --version
```

The test `pebble_issue` is skipped on purpose (`ignored`); this is expected. With little RAM the build aborts with "killed": create swap (see [Troubleshooting](fehlersuche.md#8-variant-c-sedat)).

### 6.4 Installing: user, folders, program

```bash
sudo useradd --system --home-dir /var/lib/sedat --no-create-home \
    --shell /usr/sbin/nologin sedat
sudo install -d -o root  -g sedat -m 0750 /etc/sedat
sudo install -d -o sedat -g sedat -m 0750 /var/lib/sedat
sudo install -m 0755 /opt/sedat/target/release/sedat /usr/local/bin/sedat
sudo install -m 0644 /opt/sedat/deploy/sedat.service /etc/systemd/system/sedat.service
```

### 6.5 Configuration `/etc/sedat/sedat.toml`

Start with **Let's Encrypt staging** (test certificate, not trusted by browsers) so that failed attempts do not hit the rate limits of the real CA.

```bash
sudo tee /etc/sedat/sedat.toml >/dev/null <<'EOF'
schema_version = 1

[server]
# plaintext listener local only (smoke test); public only TLS + redirect
listen = "127.0.0.1:8080"
listen_tls = "[::]:443"
http_redirect_listen = "[::]:80"
user = "sedat"
group = "sedat"
state_dir = "/var/lib/sedat"
admin_socket = "/run/sedat/admin.sock"
# Prometheus loopback only (optional)
# metrics_listen = "127.0.0.1:9090"

[tls]
enabled = false

[acme]
enabled = true
directory = "staging"            # after a successful test: "production"
email = "admin@ppc.at"
domains = ["www.ppcshop.online"]
dns_provider = "file"            # set the TXT by hand
dns_file = "/var/lib/sedat/acme-dns-challenge.txt"
dns_propagation_wait_secs = 300
ari = true
renew_days_before = 30

[[routes.hosts]]
host = "www.ppcshop.online"
[[routes.hosts.paths]]
prefix = "/"
upstream = "http://127.0.0.1:9080"
upstream_allowlist = ["127.0.0.1"]

[proxy_protocol]
outbound = "v2"
inbound_enabled = false
inbound_allowlist = []
inbound_placement = "before_tls"

[limits]
max_connections = 1024
max_header_bytes = 16384
max_headers = 100
max_body_bytes = 1048576
request_timeout_secs = 30
idle_timeout_secs = 60
rate_limit_per_ip = 100
rate_limit_burst = 20
ban_after_rate_limit_strikes = 20
ban_on_attack_strikes = 1
ban_duration_secs = 60
ban_extend_while_banned = true
ban_extend_min_interval_secs = 1

[embedded_docs]
enabled = false

[experimental]
h3 = false

[hardening]
landlock = "auto"
seccomp = "auto"

[security_headers]
enabled = true
content_security_policy = "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
strict_transport_security = "max-age=31536000; includeSubDomains"
permissions_policy = "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()"
referrer_policy = "strict-origin-when-cross-origin"

[logging]
level = "info"
request_id = true
request_id_header = "x-request-id"
audit_jsonl = "/var/lib/sedat/audit.jsonl"
audit_jsonl_max_bytes = 10485760
audit_jsonl_max_age_secs = 86400
EOF
sudo chown root:sedat /etc/sedat/sedat.toml
sudo chmod 0640 /etc/sedat/sedat.toml
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate && echo OK
```

Notes:

* On Debian, `listen_tls = "[::]:443"` also accepts IPv4 (dual stack). Without IPv6 on the host, write `0.0.0.0:443` and `0.0.0.0:80`.
* On first installation `admin_token` is empty: access to the admin socket only through file permissions (root). Set a token for production (`admin_token_file`, see sedat `docs/OPERATIONS.md`, section "Admin").
* More fields and their meaning: sedat `docs/CONFIG.md` and `examples/config/full.example.toml`.

### 6.6 Starting the service

```bash
sudo systemctl daemon-reload
systemd-analyze verify /etc/systemd/system/sedat.service
sudo systemctl enable --now sedat
systemctl status sedat --no-pager
sudo ss -tlnp | grep sedat                # :443, :80, 127.0.0.1:8080
```

Smoke test via the local plaintext listener (goes through sedat to the backend):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1:8080/seal/README.md
echo health   | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo ready    | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo selftest | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo upstreams| sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

### 6.7 Obtaining the certificate (ACME DNS-01)

sedat obtains the certificate itself via DNS-01; port 80 is not needed for this.

1. After starting, sedat writes the challenge to the file and to the log:
   ```bash
   sudo journalctl -u sedat -f | grep -i acme
   sudo cat /var/lib/sedat/acme-dns-challenge.txt
   ```
   Content in essence: `_acme-challenge.www.ppcshop.online. IN TXT "…"`
2. Create this **TXT** record in the DNS zone of `ppcshop.online` (at the DNS provider; do not append the zone name twice).
3. Within `dns_propagation_wait_secs` (300 s here), check that it is publicly visible:
   ```bash
   dig +short TXT _acme-challenge.www.ppcshop.online @1.1.1.1
   ```
4. After that, sedat obtains the certificate. Check:
   ```bash
   echo cert | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
   echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
     | openssl x509 -noout -issuer -subject -dates
   ```
   With staging, the issuer contains "(STAGING)".
5. **Switching to production:** set `directory = "production"` in `/etc/sedat/sedat.toml`, then
   ```bash
   sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate && sudo systemctl restart sedat
   ```
   (a reload is not enough for this). Repeat steps 1 to 4 with the new TXT value. Delete old TXT records afterwards.

**Renewal:** sedat renews by itself (ARI or 30 days before expiry). With `dns_provider = "file"`, a TXT record has to be set by hand again each time, i.e. about every 60 days. For permanent operation, set up `dns_provider = "cloudflare"` or `"webhook"` (sedat `docs/ACME_DNS01.md`, sections 3 and 4) or monitor the expiry (`echo cert | socat …`).

### 6.8 Updating sedat

Short version of sedat `docs/UPDATE.md`:

```bash
sudo cp -a /etc/sedat/sedat.toml /etc/sedat/sedat.toml.bak.$(date +%F)
sudo cp -a /usr/local/bin/sedat /usr/local/bin/sedat.bak.$(date +%F)
cd /opt/sedat
git fetch origin && git checkout main && git pull --ff-only origin main
cargo test && cargo build --release
sudo /opt/sedat/target/release/sedat --config /etc/sedat/sedat.toml --validate
sudo systemctl stop sedat
sudo install -m 0755 target/release/sedat /usr/local/bin/sedat
sudo systemctl start sedat
systemctl status sedat --no-pager
```

Way back: copy the old program `sedat.bak.<date>` back and run `systemctl restart sedat`.

Continue with [7. Acceptance test](#7-acceptance-test).

---

## 7. Acceptance test

From **another** machine (not from the server itself):

```bash
# HTTP redirects to HTTPS
curl -sI http://www.ppcshop.online/seal/ | head -3
# HTTPS responds, certificate valid (no -k needed)
curl -sI https://www.ppcshop.online/seal/README.md
# hidden files blocked -> 404
curl -s -o /dev/null -w '%{http_code}\n' https://www.ppcshop.online/seal/.git/config
# certificate and validity period
echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

On the server:

```bash
systemctl --failed                                  # empty
systemctl list-timers ppcshop-seal-abgleich.timer   # next run scheduled
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb   # "## main...origin/main", no changes
```

Checklist:

- [ ] DNS points to the server
- [ ] Firewall active, SSH with key only
- [ ] Sync timer running, last run successful
- [ ] `https://www.ppcshop.online/seal/` reachable (stage 0: 403 until the first `index.html`)
- [ ] `.git` not reachable (404)
- [ ] Certificate valid, renewal set up (certbot.timer or sedat ACME)
- [ ] Reboot rehearsed once ([Restart](neustart.md))

Once there are seals, additionally: the page shows the list, `seal/seal-000001.json` loads with `Content-Type: application/json`, `.tsr` with `application/timestamp-reply`.

---

## 8. Overview: files, services, ports

| Path | Purpose | Variant |
|---|---|---|
| `/opt/ppcshop-seal/` | clone of the repository (owner `seal-sync`) | all |
| `/etc/systemd/system/ppcshop-seal-abgleich.{service,timer}` | sync with GitHub every 15 min | all |
| `/etc/nftables.conf` | firewall | all |
| `/etc/ssh/sshd_config.d/10-haertung.conf` | SSH hardening | all |
| `/etc/nginx/sites-available/ppcshop-seal` | site (public or backend 127.0.0.1:9080) | A, C |
| `/etc/apache2/sites-available/ppcshop-seal.conf` | site (public or backend 127.0.0.1:9080) | B, C |
| `/etc/apache2/sites-available/ppcshop-seal-le-ssl.conf` | TLS site, created by certbot | B |
| `/etc/apache2/ports.conf` | only `Listen 127.0.0.1:9080` | C (Apache) |
| `/etc/letsencrypt/` | certificates from certbot | A, B |
| `/opt/sedat/` | source code and build of sedat | C |
| `/usr/local/bin/sedat` | program | C |
| `/etc/sedat/sedat.toml` | configuration (root:sedat 0640) | C |
| `/var/lib/sedat/` | state: active configuration, ACME account and certificates, audit log | C |
| `/run/sedat/admin.sock` | admin socket | C |
| `/etc/systemd/system/sedat.service` | service | C |

| Service | A | B | C |
|---|---|---|---|
| `nftables` | ✓ | ✓ | ✓ |
| `ppcshop-seal-abgleich.timer` | ✓ | ✓ | ✓ |
| `nginx` | ✓ (80/443) | – | ✓ (only 127.0.0.1:9080) or Apache |
| `apache2` | – | ✓ (80/443) | or ✓ (only 127.0.0.1:9080) |
| `certbot.timer` | ✓ | ✓ | – |
| `sedat` | – | – | ✓ (80/443, 127.0.0.1:8080) |
