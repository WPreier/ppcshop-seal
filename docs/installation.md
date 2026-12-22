# Installation ab frischem Debian 13

**Deutsch** · [English](../en/docs/installation.md)

Diese Anleitung richtet einen Server ein, der die öffentlichen Siegel aus diesem Repository unter `https://www.ppcshop.online/seal/` ausliefert. Ausgangspunkt ist ein frisch installiertes **Debian 13 „trixie“** mit nichts als dem Basissystem (bei der Installation nur „SSH-Server“ und „Standard-Systemwerkzeuge“ gewählt).

Verwandte Dokumente: [Installation auf einem bestehenden Server](installation-bestehender-server.md) · [Neustart](neustart.md) · [Fehlersuche](fehlersuche.md) · Verfahren und täglicher Lauf: PPCShop `docs/betrieb-siegel.md`.

## Inhalt

1. [Überblick und Varianten](#1-überblick-und-varianten)
2. [Voraussetzungen](#2-voraussetzungen)
3. [Grundsystem (für alle Varianten)](#3-grundsystem-für-alle-varianten)
4. [Variante A: nginx](#4-variante-a-nginx)
5. [Variante B: Apache](#5-variante-b-apache)
6. [Variante C: sedat vorn, nginx oder Apache dahinter](#6-variante-c-sedat-vorn-nginx-oder-apache-dahinter)
7. [Abnahme](#7-abnahme)
8. [Übersicht: Dateien, Dienste, Ports](#8-übersicht-dateien-dienste-ports)

---

## 1. Überblick und Varianten

```text
GitHub: WPreier/ppcshop-seal  (täglicher Siegellauf pusht um ca. 02:15)
          │  git fetch + merge --ff-only, alle 15 Minuten (systemd-Timer)
          ▼
/opt/ppcshop-seal   (Klon, nur lesend ausgeliefert)
          │
          ▼
Webserver ──► https://www.ppcshop.online/seal/
```

Der Webserver liefert nur statische Dateien aus. Er schreibt nie in das Repository und hat keinen Schreibzugang zu GitHub. Der Abgleich holt nur „vorwärts“ (`--ff-only`): Würde jemand die Historie auf GitHub umschreiben, bleibt der Server auf dem alten Stand und der Abgleich meldet einen Fehler (siehe [Fehlersuche](fehlersuche.md#6-abgleich-mit-github)).

| Variante | Wer hält Port 80/443 | TLS-Zertifikat | Wann nehmen |
|---|---|---|---|
| **A nginx** | nginx | certbot (HTTP-01) | einfachster Weg, Standard |
| **B Apache** | Apache | certbot (HTTP-01) | wenn auf dem Host schon Apache-Wissen/-Werkzeuge da sind |
| **C sedat** | [sedat](https://github.com/WPreier/sedat) (Reverse-Proxy in Rust, PPC) | sedat selbst, ACME DNS-01 | Zielbild laut PPCShop (`stufe-0.md`: Seite `/seal/` mit dem ersten sedat-Dienst); sedat liefert keine Dateien aus, daher läuft nginx oder Apache **nur auf 127.0.0.1** dahinter |

Pro Server genau **eine** Variante. Abschnitt 3 ist für alle gleich, danach nur den Abschnitt der gewählten Variante.

Schreibweise: Befehle mit `sudo` laufen als Administrator. `www.ppcshop.online` und `admin@ppc.at` sind durch die echten Werte zu ersetzen, wo sie abweichen.

Verzeichnisse: Alles, was diese Anleitung selbst installiert, liegt unter **`/opt/<name>`** (Klon `/opt/ppcshop-seal`, sedat-Quellcode `/opt/sedat`); Programme liegen immer in **`/usr/local/bin`** (z. B. `/usr/local/bin/sedat`). Konfiguration, Zustand und Logs bleiben an den Debian-üblichen Orten (`/etc`, `/var/lib`, `/var/log`).

Läuft auf dem Server schon etwas (Webserver, Firewall, andere Seiten), statt dieser Anleitung [Installation auf einem bestehenden Server](installation-bestehender-server.md) nehmen.

---

## 2. Voraussetzungen

| Was | Wert / Hinweis |
|---|---|
| Server | Debian 13 amd64 oder arm64, ab 1 vCPU, 1 GB RAM, 10 GB Platte. Für Variante C beim **Bauen** von sedat mindestens 2 GB RAM (oder Swap) und ca. 3 GB freien Platz |
| Netz | öffentliche IPv4 (und gern IPv6), eingehend TCP 22, 80, 443 erlaubt |
| DNS | `A`- (und ggf. `AAAA`-)Eintrag für `www.ppcshop.online` zeigt auf den Server, **bevor** das Zertifikat geholt wird. Für Variante C zusätzlich Zugriff auf die DNS-Zone (TXT-Einträge `_acme-challenge`) |
| Zugang | Konsole oder SSH als `root` bzw. als Benutzer mit `sudo` |
| E-Mail | Adresse für Let's-Encrypt-Hinweise (Ablauf, Sperren) |

Prüfen, dass DNS stimmt (von irgendeinem Rechner):

```bash
dig +short A www.ppcshop.online
dig +short AAAA www.ppcshop.online
```

---

## 3. Grundsystem (für alle Varianten)

### 3.1 Anmelden und sudo

Wurde bei der Installation ein root-Passwort gesetzt, ist `sudo` nicht installiert. Dann einmal als root:

```bash
su -
apt update
apt install -y sudo
adduser ppcshop             # gemeinsamer Admin-Benutzer (Siegel-Server und PPCShop)
usermod -aG sudo ppcshop
exit
```

Danach ab- und als dieser Benutzer wieder anmelden. Alle weiteren Schritte laufen als dieser Benutzer mit `sudo`.

### 3.2 Paketquellen und Updates

Debian 13 nutzt `/etc/apt/sources.list.d/debian.sources` (deb822-Format). Prüfen, dass `trixie`, `trixie-updates` und `trixie-security` mit den Komponenten `main` (bei Bedarf `non-free-firmware`) enthalten sind:

```bash
cat /etc/apt/sources.list.d/debian.sources
```

Erwartet (sinngemäß):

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

Steht noch ein CD-/DVD-Eintrag in `/etc/apt/sources.list`, diese Zeile auskommentieren. Dann:

```bash
sudo apt update
sudo apt full-upgrade -y
sudo apt install -y ca-certificates curl git nftables unattended-upgrades \
    apt-listchanges needrestart dnsutils less vim-tiny
```

Wurde dabei ein neuer Kernel installiert: `sudo systemctl reboot` (Ablauf siehe [Neustart](neustart.md)).

### 3.3 Hostname, Zeitzone, Uhrzeit

```bash
sudo hostnamectl set-hostname seal-web
sudo timedatectl set-timezone Europe/Vienna
sudo apt install -y systemd-timesyncd
sudo timedatectl set-ntp true
timedatectl                    # "System clock synchronized: yes"
```

Eine richtige Uhr ist Pflicht: TLS-Zertifikate und die Zeiten in den Logs hängen davon ab.

### 3.4 SSH absichern

Vorher den eigenen öffentlichen SSH-Schlüssel hinterlegen (vom eigenen Rechner aus):

```bash
ssh-copy-id ppcshop@<server>
```

In einer **zweiten** Sitzung prüfen, dass die Anmeldung mit Schlüssel klappt. Erst dann:

```bash
sudo tee /etc/ssh/sshd_config.d/10-haertung.conf >/dev/null <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
X11Forwarding no
EOF
sudo sshd -t && sudo systemctl reload ssh
```

Die bestehende Sitzung offen lassen, bis eine neue Anmeldung erfolgreich war.

### 3.5 Automatische Sicherheitsupdates

```bash
sudo dpkg-reconfigure -plow unattended-upgrades    # "Ja" wählen
systemctl list-timers apt-daily-upgrade.timer
```

`needrestart` startet nach Updates betroffene Dienste neu bzw. meldet, wenn ein Neustart des Rechners nötig ist.

### 3.6 Firewall (nftables)

Regeln für alle Varianten: SSH (begrenzt), HTTP und HTTPS.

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
        # udp dport 443 accept   # nur Variante C mit HTTP/3 (experimental.h3)
    }
    chain forward {
        type filter hook forward priority filter; policy drop;
    }
    chain output {
        type filter hook output priority filter; policy accept;
    }
}
EOF
sudo nft -c -f /etc/nftables.conf          # nur prüfen
sudo systemctl enable --now nftables
sudo nft list ruleset
```

Wichtig: Die SSH-Sitzung offen lassen und in einer zweiten Sitzung testen, ob man noch hineinkommt. Läuft der Server bei einem Anbieter mit eigener Firewall (Cloud-Sicherheitsgruppe), dort dieselben Ports freigeben.

### 3.7 Siegel-Repository holen

Ein eigener Systembenutzer `seal-sync` besitzt den Klon; der Webserver liest nur.

```bash
sudo useradd --system --home-dir /opt/ppcshop-seal --no-create-home \
    --shell /usr/sbin/nologin seal-sync
sudo install -d -o seal-sync -g seal-sync -m 0755 /opt/ppcshop-seal
sudo -u seal-sync git clone https://github.com/WPreier/ppcshop-seal.git /opt/ppcshop-seal
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
```

Das Repository ist öffentlich; für das Lesen braucht es keinen Schlüssel. Dateien sind danach `0644`, Ordner `0755`, also für den Webserver lesbar.

### 3.8 Abgleich mit GitHub (systemd-Timer)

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

Der tägliche Siegellauf pusht um ca. 02:15 Wiener Zeit; spätestens 15 Minuten danach ist das neue Siegel auf dem Server.

**Jetzt weiter mit genau einer Variante: [A nginx](#4-variante-a-nginx), [B Apache](#5-variante-b-apache) oder [C sedat](#6-variante-c-sedat-vorn-nginx-oder-apache-dahinter).**

---

## 4. Variante A: nginx

### 4.1 Installieren

```bash
sudo apt install -y nginx
sudo rm -f /etc/nginx/sites-enabled/default
sudo tee /etc/nginx/conf.d/00-haertung.conf >/dev/null <<'EOF'
server_tokens off;
EOF
```

### 4.2 Seite einrichten

```bash
sudo tee /etc/nginx/sites-available/ppcshop-seal >/dev/null <<'EOF'
# ppcshop-seal: statische Siegel unter /seal/
# Siegel und Zeitstempel ändern sich nie -> lange cachen; index.html immer neu prüfen.
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}

server {
    listen 80;
    listen [::]:80;
    server_name www.ppcshop.online;

    # Versteckte Dateien (.git, .gitattributes, ...) nie ausliefern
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

Prüfen (noch ohne TLS):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md
curl -s  -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/.git/config   # 404
```

Hinweis: Solange der Shop noch keine Siegel erzeugt (Stufe 0), gibt es kein `index.html`; `/seal/` antwortet dann mit **403** (kein Index, `autoindex off`). Das ist erwartet.

### 4.3 TLS mit Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
```

certbot ergänzt die Seite um einen `listen 443 ssl`-Block und leitet HTTP auf HTTPS um. Die Erneuerung läuft über `certbot.timer`:

```bash
systemctl list-timers certbot.timer
sudo certbot renew --dry-run
```

### 4.4 HTTP/2 und HSTS (nach erfolgreichem TLS)

In `/etc/nginx/sites-available/ppcshop-seal` im von certbot angelegten `server`-Block mit `listen 443 ssl` ergänzen:

```nginx
    http2 on;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

Achtung: Weil `location /seal/` eigene `add_header` setzt, gelten Header aus dem `server`-Block dort nicht. Die HSTS-Zeile daher **zusätzlich** in `location /seal/` eintragen. Dann:

```bash
sudo nginx -t && sudo systemctl reload nginx
curl -sI https://www.ppcshop.online/seal/README.md
```

Weiter mit [7. Abnahme](#7-abnahme).

---

## 5. Variante B: Apache

### 5.1 Installieren

```bash
sudo apt install -y apache2
sudo a2enmod headers alias
sudo a2dissite 000-default
sudo sed -i 's/^ServerTokens .*/ServerTokens Prod/; s/^ServerSignature .*/ServerSignature Off/' \
    /etc/apache2/conf-available/security.conf
```

### 5.2 Seite einrichten

```bash
sudo tee /etc/apache2/sites-available/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: statische Siegel unter /seal/
<VirtualHost *:80>
    ServerName www.ppcshop.online
    DocumentRoot /var/www/html

    RedirectMatch 302 ^/$ /seal/
    RedirectMatch 301 ^/seal$ /seal/
    # Versteckte Dateien (.git, .gitattributes, ...) nie ausliefern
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
            # Siegel und Zeitstempel ändern sich nie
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

Prüfen (noch ohne TLS):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md
curl -s  -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/.git/config   # 404
```

Solange es kein `index.html` gibt (Stufe 0), antwortet `/seal/` mit **403**. Das ist erwartet.

### 5.3 TLS mit Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-apache
sudo certbot --apache -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
systemctl list-timers certbot.timer
sudo certbot renew --dry-run
```

certbot legt `/etc/apache2/sites-available/ppcshop-seal-le-ssl.conf` an und leitet HTTP auf HTTPS um.

### 5.4 HTTP/2 und HSTS (nach erfolgreichem TLS)

```bash
sudo a2enmod http2
```

In `/etc/apache2/sites-available/ppcshop-seal-le-ssl.conf` innerhalb von `<VirtualHost *:443>` ergänzen:

```apache
    Protocols h2 http/1.1
    Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
```

```bash
sudo apachectl configtest && sudo systemctl reload apache2
curl -sI https://www.ppcshop.online/seal/README.md
```

HTTP/2 braucht das MPM `event` (Debian-Standard, solange kein mod_php installiert ist): `apachectl -V | grep -i mpm`.

Weiter mit [7. Abnahme](#7-abnahme).

---

## 6. Variante C: sedat vorn, nginx oder Apache dahinter

```text
Internet ──TCP 443/80──► sedat (TLS, ACME DNS-01, Limits, Sperren, Sicherheits-Header)
                           │ PROXY Protocol v2, http://127.0.0.1:9080
                           ▼
                         nginx (oder Apache) nur auf 127.0.0.1:9080 ──► /opt/ppcshop-seal
```

sedat ist ein Reverse-Proxy und liefert selbst keine Dateien aus. Deshalb läuft ein schlanker nginx (6.1a) **oder** Apache (6.1b) nur auf der Loopback-Adresse. sedat schickt standardmäßig einen PROXY-Protocol-v2-Kopf mit der echten Client-Adresse voran; das Backend muss ihn erwarten (sonst siehe [Fehlersuche](fehlersuche.md#8-variante-c-sedat)).

Quelle für alle sedat-Angaben: Repository [WPreier/sedat](https://github.com/WPreier/sedat), `docs/INSTALL.md`, `docs/OPERATIONS.md`, `docs/ACME_DNS01.md` (Stand 0.2.17).

### 6.1a Backend nginx (empfohlen)

```bash
sudo apt install -y nginx
sudo rm -f /etc/nginx/sites-enabled/default          # sonst belegt nginx Port 80
echo 'server_tokens off;' | sudo tee /etc/nginx/conf.d/00-haertung.conf >/dev/null

sudo tee /etc/nginx/sites-available/ppcshop-seal >/dev/null <<'EOF'
# Backend für sedat: nur Loopback, PROXY Protocol v2 von sedat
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
        # Sicherheits-Header setzt sedat ([security_headers]); hier nur Cache
        add_header Cache-Control $seal_cache always;
    }

    access_log /var/log/nginx/ppcshop-seal.access.log;
    error_log  /var/log/nginx/ppcshop-seal.error.log;
}
EOF
sudo ln -s /etc/nginx/sites-available/ppcshop-seal /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo ss -tlnp | grep -E ':(80|443|9080)\b'           # nur 127.0.0.1:9080 von nginx
```

### 6.1b Backend Apache (statt 6.1a)

```bash
sudo apt install -y apache2
sudo a2enmod headers alias remoteip
sudo a2dissite 000-default
sudo sed -i 's/^ServerTokens .*/ServerTokens Prod/; s/^ServerSignature .*/ServerSignature Off/' \
    /etc/apache2/conf-available/security.conf
# Apache nur auf Loopback 9080 (nicht 80/443)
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
sudo ss -tlnp | grep -E ':(80|443|9080)\b'           # nur 127.0.0.1:9080 von apache2
```

Mit PROXY Protocol kann man das Backend nicht mehr direkt mit `curl` testen (es erwartet den PROXY-Kopf). Getestet wird über sedat (6.6). Für einen Direkttest: `curl --haproxy-protocol -H 'Host: www.ppcshop.online' http://127.0.0.1:9080/seal/README.md` (curl sendet PROXY v1, nginx und Apache verstehen beide Versionen).

### 6.2 Werkzeuge zum Bauen

sedat gibt es (noch) nicht als Debian-Paket und ohne Release-Tags; es wird aus dem Quellcode gebaut. Laut sedat-`Cargo.toml` braucht es Rust ab 1.75; installiert wird wie in sedat `docs/INSTALL.md` über **rustup** (aktuelles stabiles Rust), als normaler Benutzer, nicht als root.

```bash
sudo apt install -y build-essential cmake pkg-config git curl ca-certificates socat
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

`cmake` braucht die TLS-Bibliothek aws-lc-rs beim Bauen (wie im sedat-`deploy/Dockerfile`). `socat` ist für den Admin-Socket.

### 6.3 Bauen und testen

```bash
sudo install -d -o "$USER" -g "$USER" /opt/sedat
git clone https://github.com/WPreier/sedat.git /opt/sedat
cd /opt/sedat
git log --oneline -1          # gebauten Stand notieren (es gibt keine Tags)
cargo test
cargo build --release
./target/release/sedat --version
```

Der Test `pebble_issue` ist absichtlich übersprungen (`ignored`); das ist erwartet. Bei wenig RAM bricht der Bau mit „killed“ ab: Swap anlegen (siehe [Fehlersuche](fehlersuche.md#8-variante-c-sedat)).

### 6.4 Installieren: Benutzer, Ordner, Programm

```bash
sudo useradd --system --home-dir /var/lib/sedat --no-create-home \
    --shell /usr/sbin/nologin sedat
sudo install -d -o root  -g sedat -m 0750 /etc/sedat
sudo install -d -o sedat -g sedat -m 0750 /var/lib/sedat
sudo install -m 0755 /opt/sedat/target/release/sedat /usr/local/bin/sedat
sudo install -m 0644 /opt/sedat/deploy/sedat.service /etc/systemd/system/sedat.service
```

### 6.5 Konfiguration `/etc/sedat/sedat.toml`

Zuerst mit **Let's Encrypt Staging** (Testzertifikat, im Browser nicht vertrauenswürdig), damit Fehlversuche keine Rate-Limits der echten CA treffen.

```bash
sudo tee /etc/sedat/sedat.toml >/dev/null <<'EOF'
schema_version = 1

[server]
# Klartext-Listener nur lokal (Rauchtest); öffentlich nur TLS + Umleitung
listen = "127.0.0.1:8080"
listen_tls = "[::]:443"
http_redirect_listen = "[::]:80"
user = "sedat"
group = "sedat"
state_dir = "/var/lib/sedat"
admin_socket = "/run/sedat/admin.sock"
# Prometheus nur Loopback (optional)
# metrics_listen = "127.0.0.1:9090"

[tls]
enabled = false

[acme]
enabled = true
directory = "staging"            # nach erfolgreichem Test: "production"
email = "admin@ppc.at"
domains = ["www.ppcshop.online"]
dns_provider = "file"            # TXT von Hand setzen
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

Hinweise:

* `listen_tls = "[::]:443"` nimmt auf Debian auch IPv4 an (Dual-Stack). Ohne IPv6 auf dem Host `0.0.0.0:443` bzw. `0.0.0.0:80` schreiben.
* Bei der Erstinstallation ist `admin_token` leer: Zugriff auf den Admin-Socket nur über Dateirechte (root). Für Produktion ein Token setzen (`admin_token_file`, siehe sedat `docs/OPERATIONS.md`, Abschnitt „Admin“).
* Mehr Felder und Bedeutung: sedat `docs/CONFIG.md` und `examples/config/full.example.toml`.

### 6.6 Dienst starten

```bash
sudo systemctl daemon-reload
systemd-analyze verify /etc/systemd/system/sedat.service
sudo systemctl enable --now sedat
systemctl status sedat --no-pager
sudo ss -tlnp | grep sedat                # :443, :80, 127.0.0.1:8080
```

Rauchtest über den lokalen Klartext-Listener (geht durch sedat zum Backend):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1:8080/seal/README.md
echo health   | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo ready    | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo selftest | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo upstreams| sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

### 6.7 Zertifikat holen (ACME DNS-01)

sedat holt das Zertifikat selbst über DNS-01; Port 80 wird dafür nicht gebraucht.

1. Nach dem Start schreibt sedat die Challenge in die Datei und ins Log:
   ```bash
   sudo journalctl -u sedat -f | grep -i acme
   sudo cat /var/lib/sedat/acme-dns-challenge.txt
   ```
   Inhalt sinngemäß: `_acme-challenge.www.ppcshop.online. IN TXT "…"`
2. Diesen **TXT**-Eintrag in der DNS-Zone von `ppcshop.online` anlegen (beim DNS-Anbieter; Zonennamen nicht doppelt anhängen).
3. Innerhalb von `dns_propagation_wait_secs` (hier 300 s) prüfen, dass er öffentlich sichtbar ist:
   ```bash
   dig +short TXT _acme-challenge.www.ppcshop.online @1.1.1.1
   ```
4. Danach holt sedat das Zertifikat. Prüfen:
   ```bash
   echo cert | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
   echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
     | openssl x509 -noout -issuer -subject -dates
   ```
   Bei Staging steht im Aussteller „(STAGING)“.
5. **Umstellen auf Production:** in `/etc/sedat/sedat.toml` `directory = "production"` setzen, dann
   ```bash
   sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate && sudo systemctl restart sedat
   ```
   (ein Reload genügt dafür nicht). Schritte 1 bis 4 mit dem neuen TXT-Wert wiederholen. Alte TXT-Einträge danach löschen.

**Erneuerung:** sedat erneuert selbst (ARI bzw. 30 Tage vor Ablauf). Mit `dns_provider = "file"` muss dabei jedes Mal wieder ein TXT von Hand gesetzt werden, also etwa alle 60 Tage. Für Dauerbetrieb `dns_provider = "cloudflare"` oder `"webhook"` einrichten (sedat `docs/ACME_DNS01.md`, Abschnitte 3 und 4) oder den Ablauf überwachen (`echo cert | socat …`).

### 6.8 sedat aktualisieren

Kurzfassung von sedat `docs/UPDATE.md`:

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

Rückweg: altes Programm `sedat.bak.<Datum>` zurückkopieren und `systemctl restart sedat`.

Weiter mit [7. Abnahme](#7-abnahme).

---

## 7. Abnahme

Von einem **anderen** Rechner aus (nicht vom Server selbst):

```bash
# HTTP leitet auf HTTPS um
curl -sI http://www.ppcshop.online/seal/ | head -3
# HTTPS antwortet, Zertifikat gültig (kein -k nötig)
curl -sI https://www.ppcshop.online/seal/README.md
# Versteckte Dateien gesperrt -> 404
curl -s -o /dev/null -w '%{http_code}\n' https://www.ppcshop.online/seal/.git/config
# Zertifikat und Laufzeit
echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

Auf dem Server:

```bash
systemctl --failed                                  # leer
systemctl list-timers ppcshop-seal-abgleich.timer   # nächster Lauf geplant
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb   # "## main...origin/main", keine Änderungen
```

Checkliste:

- [ ] DNS zeigt auf den Server
- [ ] Firewall aktiv, SSH nur mit Schlüssel
- [ ] Abgleich-Timer läuft, letzter Lauf erfolgreich
- [ ] `https://www.ppcshop.online/seal/` erreichbar (Stufe 0: 403 bis zum ersten `index.html`)
- [ ] `.git` nicht erreichbar (404)
- [ ] Zertifikat gültig, Erneuerung eingerichtet (certbot.timer bzw. sedat ACME)
- [ ] Neustart einmal geprobt ([Neustart](neustart.md))

Sobald Siegel da sind, zusätzlich: Seite zeigt die Liste, `seal/seal-000001.json` lädt mit `Content-Type: application/json`, `.tsr` mit `application/timestamp-reply`.

---

## 8. Übersicht: Dateien, Dienste, Ports

| Pfad | Zweck | Variante |
|---|---|---|
| `/opt/ppcshop-seal/` | Klon des Repositorys (Eigentümer `seal-sync`) | alle |
| `/etc/systemd/system/ppcshop-seal-abgleich.{service,timer}` | Abgleich mit GitHub alle 15 min | alle |
| `/etc/nftables.conf` | Firewall | alle |
| `/etc/ssh/sshd_config.d/10-haertung.conf` | SSH-Härtung | alle |
| `/etc/nginx/sites-available/ppcshop-seal` | Seite (öffentlich bzw. Backend 127.0.0.1:9080) | A, C |
| `/etc/apache2/sites-available/ppcshop-seal.conf` | Seite (öffentlich bzw. Backend 127.0.0.1:9080) | B, C |
| `/etc/apache2/sites-available/ppcshop-seal-le-ssl.conf` | TLS-Seite, von certbot angelegt | B |
| `/etc/apache2/ports.conf` | nur `Listen 127.0.0.1:9080` | C (Apache) |
| `/etc/letsencrypt/` | Zertifikate von certbot | A, B |
| `/opt/sedat/` | Quellcode und Bau von sedat | C |
| `/usr/local/bin/sedat` | Programm | C |
| `/etc/sedat/sedat.toml` | Konfiguration (root:sedat 0640) | C |
| `/var/lib/sedat/` | Zustand: aktive Konfiguration, ACME-Konto und Zertifikate, Audit-Log | C |
| `/run/sedat/admin.sock` | Admin-Socket | C |
| `/etc/systemd/system/sedat.service` | Dienst | C |

| Dienst | A | B | C |
|---|---|---|---|
| `nftables` | ✓ | ✓ | ✓ |
| `ppcshop-seal-abgleich.timer` | ✓ | ✓ | ✓ |
| `nginx` | ✓ (80/443) | – | ✓ (nur 127.0.0.1:9080) oder Apache |
| `apache2` | – | ✓ (80/443) | oder ✓ (nur 127.0.0.1:9080) |
| `certbot.timer` | ✓ | ✓ | – |
| `sedat` | – | – | ✓ (80/443, 127.0.0.1:8080) |
