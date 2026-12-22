# Installation auf einem bestehenden Server

**Deutsch** · [English](../en/docs/installation-bestehender-server.md)

Diese Prozedur bringt die öffentlichen Siegel unter `https://www.ppcshop.online/seal/` auf einen Server, **auf dem schon etwas läuft**: ein Webserver mit anderen Seiten, eine eingerichtete Firewall, vorhandene Zertifikate, Benutzer und SSH-Zugang. Sie fügt nur hinzu, was für die Siegel nötig ist, und lässt alles Bestehende stehen.

Für einen frisch installierten Server gilt stattdessen [Installation ab frischem Debian 13](installation.md). Diese Prozedur verweist für gleiche Schritte dorthin.

Verwandte Dokumente: [Installation](installation.md) · [Neustart](neustart.md) · [Fehlersuche](fehlersuche.md)

## Inhalt

1. [Was diese Prozedur ändert und was nicht](#1-was-diese-prozedur-ändert-und-was-nicht)
2. [Bestandsaufnahme](#2-bestandsaufnahme)
3. [Fall wählen](#3-fall-wählen)
4. [Sicherung vor dem Eingriff](#4-sicherung-vor-dem-eingriff)
5. [Admin-Benutzer, Pakete, Klon und Abgleich](#5-admin-benutzer-pakete-klon-und-abgleich)
6. [Webserver anbinden](#6-webserver-anbinden)
7. [Firewall](#7-firewall)
8. [TLS-Zertifikat](#8-tls-zertifikat)
9. [Umzug einer älteren Installation aus /srv](#9-umzug-einer-älteren-installation-aus-srv)
10. [Abnahme](#10-abnahme)
11. [Rückbau](#11-rückbau)
12. [Übersicht: was dazukommt](#12-übersicht-was-dazukommt)

---

## 1. Was diese Prozedur ändert und was nicht

**Verzeichnisse (fest):**

| Was | Wo |
|---|---|
| Installationsverzeichnis | **`/opt/ppcshop-seal`** (Klon des Repositorys); allgemein `/opt/<name>`, z. B. `/opt/sedat` für den sedat-Quellcode |
| Programme | **`/usr/local/bin`** (z. B. `/usr/local/bin/sedat`) |
| Konfiguration, Zustand, Logs | wie in der [Installation](installation.md): `/etc`, `/var/lib`, `/var/log` |

**Kommt dazu:** Admin-Benutzer `ppcshop` (falls noch nicht vorhanden), Systembenutzer `seal-sync`, Klon `/opt/ppcshop-seal`, die Units `ppcshop-seal-abgleich.{service,timer}`, ein Konfigurationsstück für den vorhandenen Webserver (oder eine eigene Seite) und, falls nötig, der Name `www.ppcshop.online` im Zertifikat.

**Bleibt unangetastet:** Hostname, Zeitzone, SSH-Konfiguration, Paketquellen, die bestehende Firewall (es wird höchstens eine Regel ergänzt), andere Seiten und die Default-Seite des Webservers, bestehende Zertifikate anderer Namen.

Abschnitt 3.1 bis 3.6 der [Installation](installation.md) (sudo, Updates, Hostname, SSH, automatische Updates, Firewall) werden auf einem bestehenden Server **nicht** ausgeführt. Vor allem nicht 3.6: deren `/etc/nftables.conf` beginnt mit `flush ruleset` und würde alle vorhandenen Regeln löschen (auch die von Docker, fail2ban usw.).

Voraussetzung: Debian 12 „bookworm“ oder 13 „trixie“ mit systemd, Zugang mit `sudo`. Andere Systeme gehen sinngemäß, Paketnamen und Pfade können abweichen.

---

## 2. Bestandsaufnahme

Alle Befehle nur lesend. Die Ausgabe am besten mitschreiben, sie hilft beim Rückbau und bei der Fehlersuche:

```bash
script -a ~/bestand-vor-ppcshop-seal-$(date +%F).txt    # Mitschnitt starten, am Ende mit "exit" beenden
```

### 2.1 System

```bash
cat /etc/debian_version; . /etc/os-release; echo "$PRETTY_NAME"
uname -m
df -h / /opt 2>/dev/null
timedatectl | grep -E 'zone|synchronized'
systemctl --failed --no-legend
```

Erwartet: Debian 12 oder 13, mindestens ca. 200 MB frei für den Klon (Variante C zum Bauen von sedat ca. 3 GB), Uhr synchronisiert. Steht schon ein Dienst auf „failed“, das **vorher** notieren, damit es später nicht der Siegel-Installation zugeschrieben wird.

### 2.2 Wer hält Port 80 und 443?

```bash
sudo ss -tlnp | grep -E ':(80|443|8080|9080)\b'
```

| Ausgabe zeigt | Fall |
|---|---|
| `nginx` auf 80/443 | [Fall 1](#61-fall-1-nginx-läuft-schon) |
| `apache2` auf 80/443 | [Fall 2](#62-fall-2-apache-läuft-schon) |
| nichts auf 80/443 | [Fall 3](#63-fall-3-port-80443-frei) |
| `sedat` auf 80/443 | [Fall 4](#64-fall-4-sedat-läuft-schon-vorn) |
| etwas anderes (`docker-proxy`, `caddy`, `traefik`, `haproxy`, …) | [Fall 5](#65-fall-5-anderer-proxy-vorn) |

Ist Port 9080 schon belegt, in Fall 4 und 5 für das Siegel-Backend einen anderen freien Port auf 127.0.0.1 nehmen (z. B. 9081) und überall gleich ersetzen.

### 2.3 Gibt es schon eine Seite für www.ppcshop.online?

```bash
# nginx
sudo nginx -T 2>/dev/null | grep -nE '^# configuration file|server_name|listen' | grep -B2 -A2 'ppcshop.online'
# Apache
sudo apache2ctl -S 2>/dev/null | grep -i ppcshop
```

Merken: **Datei** und ob es einen Block für Port **443** gibt. Davon hängt ab, ob in Abschnitt 6 ein Stück in eine vorhandene Seite eingefügt oder eine neue Seite angelegt wird.

Außerdem prüfen, dass `/seal/` dort noch nicht anders belegt ist:

```bash
sudo nginx -T 2>/dev/null | grep -n 'seal'          # bzw.
sudo grep -rn 'seal' /etc/apache2/sites-enabled/ /etc/apache2/conf-enabled/
```

### 2.4 Firewall

```bash
sudo nft list ruleset 2>/dev/null | head -50
sudo iptables -S 2>/dev/null | head -30
sudo ufw status verbose 2>/dev/null
systemctl is-active nftables ufw firewalld docker fail2ban 2>/dev/null
```

### 2.5 Zertifikate

```bash
sudo certbot certificates 2>/dev/null
echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
  | openssl x509 -noout -subject -ext subjectAltName -dates 2>/dev/null
```

### 2.6 Reste einer früheren Installation

```bash
id seal-sync 2>/dev/null
ls -ld /opt/ppcshop-seal /srv/ppcshop-seal 2>/dev/null
systemctl list-unit-files 'ppcshop-seal*' --no-legend
```

Gibt es `/srv/ppcshop-seal` (Installation nach Doku-Version 0.2.0 bis 0.3.1), zuerst [Abschnitt 9](#9-umzug-einer-älteren-installation-aus-srv) und dann ab [Abschnitt 6](#6-webserver-anbinden) nur noch prüfen. Existiert `/opt/ppcshop-seal` schon und ist es kein Klon dieses Repositorys, **abbrechen** und klären, wem der Ordner gehört.

### 2.7 Andere Seiten: Stand vorher festhalten

Für jede andere Seite auf dem Server den Statuscode notieren, damit nach dem Eingriff verglichen werden kann:

```bash
for u in https://www.ppcshop.online/ https://<andere-seite>/; do
  printf '%s %s\n' "$(curl -s -o /dev/null -w '%{http_code}' "$u")" "$u"
done
```

---

## 3. Fall wählen

| Fall | Lage | Was passiert |
|---|---|---|
| **1** | nginx hält 80/443 | Stück `snippets/ppcshop-seal.conf` in die vorhandene Seite einbinden, oder neue Seite neben die anderen |
| **2** | Apache hält 80/443 | Stück `ppcshop-seal.conf` in den vorhandenen VirtualHost einbinden, oder neuer VirtualHost |
| **3** | 80/443 frei | Variante A, B oder C aus der [Installation](installation.md) ab Abschnitt 4, ohne Abschnitt 3.1 bis 3.6 |
| **4** | sedat vorn | Siegel-Backend auf 127.0.0.1:9080 und eine Route `/seal/` in sedat |
| **5** | anderer Proxy vorn | Siegel-Backend auf 127.0.0.1:9080 ohne PROXY Protocol, im Proxy `/seal/` dorthin leiten |

---

## 4. Sicherung vor dem Eingriff

```bash
sudo tar -czf /root/vor-ppcshop-seal-$(date +%F).tar.gz \
    --ignore-failed-read \
    /etc/nginx /etc/apache2 /etc/sedat /etc/nftables.conf /etc/ufw /etc/letsencrypt \
    /etc/systemd/system 2>/dev/null
sudo ls -l /root/vor-ppcshop-seal-*.tar.gz
```

Wiederherstellen einzelner Dateien: `sudo tar -xzf /root/vor-ppcshop-seal-<Datum>.tar.gz -C / etc/nginx/sites-available/<datei>`.

---

## 5. Admin-Benutzer, Pakete, Klon und Abgleich

### 5.1 Admin-Benutzer `ppcshop`

Der Admin-Benutzer heißt auf allen Servern **`ppcshop`**; denselben Benutzer verwendet später auch PPCShop selbst. Er ist ein Mensch-Konto mit `sudo` und SSH-Schlüssel, nicht zu verwechseln mit dem Systembenutzer `seal-sync`, dem nur der Klon gehört.

```bash
id ppcshop 2>/dev/null || sudo adduser ppcshop
sudo usermod -aG sudo ppcshop
id ppcshop                                  # Gruppe "sudo" muss dabei sein
```

Vom eigenen Rechner aus den SSH-Schlüssel hinterlegen und in einer **zweiten** Sitzung prüfen:

```bash
ssh-copy-id ppcshop@<server>
ssh ppcshop@<server> sudo -v
```

Erlaubt die vorhandene SSH-Konfiguration nur bestimmte Benutzer (`AllowUsers`/`AllowGroups`), `ppcshop` dort ergänzen; sonst bleibt `/etc/ssh` unberührt:

```bash
sudo sshd -T | grep -iE '^(allowusers|allowgroups|passwordauthentication|permitrootlogin)'
```

Ab hier alle Schritte als `ppcshop` mit `sudo`.

### 5.2 Pakete

Nur nachinstallieren, was fehlt; kein `full-upgrade` im Zuge dieser Installation:

```bash
sudo apt update
sudo apt install -y --no-upgrade git ca-certificates curl
```

### 5.3 Klon nach /opt/ppcshop-seal

Wie [Installation 3.7](installation.md#37-siegel-repository-holen):

```bash
id seal-sync 2>/dev/null || sudo useradd --system --home-dir /opt/ppcshop-seal --no-create-home \
    --shell /usr/sbin/nologin seal-sync
sudo install -d -o seal-sync -g seal-sync -m 0755 /opt/ppcshop-seal
sudo -u seal-sync git clone https://github.com/WPreier/ppcshop-seal.git /opt/ppcshop-seal
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
namei -l /opt/ppcshop-seal/README.md        # jeder Ordner mit "x" für andere
```

Ist `/opt` auf dem Server mit `0700` oder `0750` angelegt, kann der Webserver nicht hineinsehen (403). Dann `sudo chmod o+x /opt`.

### 5.4 Abgleich-Timer

Die beiden Units genau wie in [Installation 3.8](installation.md#38-abgleich-mit-github-systemd-timer) anlegen und starten (sie verwenden schon `/opt/ppcshop-seal`). Prüfen:

```bash
systemctl status ppcshop-seal-abgleich.service --no-pager
systemctl list-timers ppcshop-seal-abgleich.timer
```

---

## 6. Webserver anbinden

Nur den Abschnitt des Falls aus [Abschnitt 3](#3-fall-wählen).

### 6.1 Fall 1: nginx läuft schon

**a) Cache-Regel** (gehört in den `http`-Kontext; Debian bindet `conf.d/*.conf` dort ein, prüfen mit `grep -n conf.d /etc/nginx/nginx.conf`):

```bash
sudo tee /etc/nginx/conf.d/ppcshop-seal-map.conf >/dev/null <<'EOF'
# ppcshop-seal: Siegel und Zeitstempel ändern sich nie -> lange cachen
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}
EOF
```

**b) Stück für die Seite:**

```bash
sudo tee /etc/nginx/snippets/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: statische Siegel unter /seal/ (in einen server-Block einbinden)
location = /seal {
    return 301 /seal/;
}

# ^~: vorhandene Regex-Locations der Seite (z. B. für *.json oder PHP) greifen hier nicht
location ^~ /seal/ {
    alias /opt/ppcshop-seal/;
    index index.html;
    autoindex off;

    # Versteckte Dateien (.git, .gitattributes, ...) nie ausliefern
    location ~ /\. {
        return 404;
    }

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
    # Setzt der server-Block HSTS, hier wiederholen (add_header wird sonst nicht vererbt):
    # add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
}
EOF
```

**c) Einbinden**, je nach Ergebnis von [2.3](#23-gibt-es-schon-eine-seite-für-wwwppcshoponline):

* **Seite für `www.ppcshop.online` vorhanden:** in deren `server`-Block mit `listen 443 ssl` (und, falls Port 80 dort nicht nur auf HTTPS umleitet, auch im Block für Port 80) eine Zeile ergänzen:
  ```nginx
      include snippets/ppcshop-seal.conf;
  ```
  Eine Weiterleitung `location = /` auf `/seal/` wie in der Installation **nicht** übernehmen: die Startseite gehört der vorhandenen Seite.
* **Keine Seite für den Namen:** eigene Seite anlegen, die anderen bleiben unberührt (die Default-Seite **nicht** entfernen):
  ```bash
  sudo tee /etc/nginx/sites-available/ppcshop-seal >/dev/null <<'EOF'
  server {
      listen 80;
      listen [::]:80;
      server_name www.ppcshop.online;

      location = / { return 302 /seal/; }
      include snippets/ppcshop-seal.conf;

      access_log /var/log/nginx/ppcshop-seal.access.log;
      error_log  /var/log/nginx/ppcshop-seal.error.log;
  }
  EOF
  sudo ln -s /etc/nginx/sites-available/ppcshop-seal /etc/nginx/sites-enabled/
  ```
  TLS danach nach [Abschnitt 8](#8-tls-zertifikat).

**d) Prüfen und laden** (Reload, kein Restart: bestehende Verbindungen bleiben, eine fehlerhafte Konfiguration wird abgelehnt):

```bash
sudo nginx -t && sudo systemctl reload nginx
curl -sI --resolve www.ppcshop.online:443:127.0.0.1 https://www.ppcshop.online/seal/README.md | head -5
curl -s -o /dev/null -w '%{http_code}\n' --resolve www.ppcshop.online:443:127.0.0.1 \
    https://www.ppcshop.online/seal/.git/config        # 404
```

Ohne TLS (neue Seite, noch kein Zertifikat): `curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md`.

### 6.2 Fall 2: Apache läuft schon

**a) Module** (nur laden, was fehlt; `a2enmod` braucht danach einen Restart, der Verbindungen trennt, also in ein ruhiges Zeitfenster legen):

```bash
sudo apache2ctl -M 2>/dev/null | grep -E 'headers|alias'
sudo a2enmod headers alias        # nur falls oben etwas fehlte
```

**b) Stück für den VirtualHost** (liegt in `conf-available`, wird aber **nicht** mit `a2enconf` global eingeschaltet, sondern gezielt im VirtualHost eingebunden):

```bash
sudo tee /etc/apache2/conf-available/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: statische Siegel unter /seal/ (per Include in einen VirtualHost, nicht a2enconf)
RedirectMatch 301 ^/seal$ /seal/
# Versteckte Dateien (.git, .gitattributes, ...) nie ausliefern
RedirectMatch 404 "^/seal/(.*/)?\."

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
EOF
```

**c) Einbinden**, je nach Ergebnis von [2.3](#23-gibt-es-schon-eine-seite-für-wwwppcshoponline):

* **VirtualHost für `www.ppcshop.online` vorhanden:** in `<VirtualHost *:443>` (und im `*:80`-Block, falls der nicht nur umleitet) ergänzen:
  ```apache
      Include /etc/apache2/conf-available/ppcshop-seal.conf
  ```
  Hat der VirtualHost eine Umschreibung auf einen Front-Controller (z. B. `RewriteRule ^ /index.php`), fängt die auch `/seal/` ab. Dann **vor** den vorhandenen `RewriteRule`-Zeilen einfügen:
  ```apache
      RewriteRule ^/seal(/|$) - [L]
  ```
  Eine `.htaccess` im `DocumentRoot` stört nicht: `/opt/ppcshop-seal` liegt außerhalb.
* **Kein VirtualHost für den Namen:** eigenen anlegen, die anderen bleiben unberührt (`000-default` **nicht** abschalten):
  ```bash
  sudo tee /etc/apache2/sites-available/ppcshop-seal.conf >/dev/null <<'EOF'
  <VirtualHost *:80>
      ServerName www.ppcshop.online
      DocumentRoot /var/www/html
      RedirectMatch 302 ^/$ /seal/
      Include /etc/apache2/conf-available/ppcshop-seal.conf
      ErrorLog  ${APACHE_LOG_DIR}/ppcshop-seal.error.log
      CustomLog ${APACHE_LOG_DIR}/ppcshop-seal.access.log combined
  </VirtualHost>
  EOF
  sudo a2ensite ppcshop-seal
  ```
  TLS danach nach [Abschnitt 8](#8-tls-zertifikat).

**d) Prüfen und laden:**

```bash
sudo apachectl configtest && sudo systemctl reload apache2     # nach a2enmod: restart statt reload
curl -sI --resolve www.ppcshop.online:443:127.0.0.1 https://www.ppcshop.online/seal/README.md | head -5
curl -s -o /dev/null -w '%{http_code}\n' --resolve www.ppcshop.online:443:127.0.0.1 \
    https://www.ppcshop.online/seal/.git/config        # 404
```

### 6.3 Fall 3: Port 80/443 frei

Läuft kein Webserver, gilt die [Installation](installation.md) ab Abschnitt 4 mit einer gewählten Variante (A nginx, B Apache, C sedat). Unterschiede auf einem bestehenden Server:

* Abschnitt 3.1 bis 3.6 auslassen (siehe [Abschnitt 1](#1-was-diese-prozedur-ändert-und-was-nicht)); Firewall nach [Abschnitt 7](#7-firewall).
* Variante C: Der Bau von sedat braucht Platz und Speicher (2 GB RAM oder Swap, ca. 3 GB Platte). Quellcode nach `/opt/sedat`, Programm nach `/usr/local/bin/sedat`, wie dort beschrieben.

### 6.4 Fall 4: sedat läuft schon vorn

1. **Backend:** Leitet sedat `www.ppcshop.online` schon an ein nginx oder Apache auf 127.0.0.1 weiter, dort das Stück aus [6.1](#61-fall-1-nginx-läuft-schon) bzw. [6.2](#62-fall-2-apache-läuft-schon) in diesen Backend-Block einbinden (der hat schon `proxy_protocol` bzw. `RemoteIPProxyProtocol On`). Sonst ein eigenes Backend wie in [Installation 6.1a/6.1b](installation.md#61a-backend-nginx-empfohlen) auf `127.0.0.1:9080` anlegen, dabei die Default-Seite nur entfernen, wenn sie nichts anderes ausliefert.
2. **Route in `/etc/sedat/sedat.toml`:** Im vorhandenen `[[routes.hosts]]`-Eintrag für `www.ppcshop.online` einen Pfad **vor** dem Eintrag `prefix = "/"` ergänzen (gibt es noch keinen Host-Eintrag, wie in [Installation 6.5](installation.md#65-konfiguration-etcsedatsedattoml) anlegen):
   ```toml
   [[routes.hosts.paths]]
   prefix = "/seal"
   upstream = "http://127.0.0.1:9080"
   upstream_allowlist = ["127.0.0.1"]
   ```
   Steht er vor `/`, greift er unabhängig davon, ob sedat den ersten oder den längsten passenden Präfix nimmt (Einzelheiten: sedat `docs/CONFIG.md`). Ist der Name noch nicht in `[acme] domains`, dort ergänzen (das braucht einen Restart, siehe [Neustart](neustart.md#2-reload-oder-restart)).
3. **Prüfen und laden:**
   ```bash
   sudo cp -a /etc/sedat/sedat.toml /etc/sedat/sedat.toml.bak.$(date +%F)
   sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate \
     && echo reload | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
   echo upstreams | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
   curl -sI https://www.ppcshop.online/seal/README.md | head -5
   ```

### 6.5 Fall 5: anderer Proxy vorn

Ein Backend wie in [Installation 6.1a](installation.md#61a-backend-nginx-empfohlen) anlegen, aber **ohne** PROXY Protocol (die meisten Proxys senden es nicht):

* `listen 127.0.0.1:9080;` statt `listen 127.0.0.1:9080 proxy_protocol;`
* die Zeilen `set_real_ip_from` und `real_ip_header proxy_protocol;` weglassen (oder auf `X-Forwarded-For` umstellen, wenn der Proxy ihn setzt)
* die Sicherheits-Header aus [6.1](#61-fall-1-nginx-läuft-schon) im Backend setzen, falls der Proxy sie nicht setzt

Im Proxy dann den Pfad `/seal` für `www.ppcshop.online` auf `http://127.0.0.1:9080` leiten (ohne Pfad umzuschreiben). Läuft der Proxy in Docker, ist `127.0.0.1` des Hosts aus dem Container nicht erreichbar: das Backend dann auf der Adresse der Docker-Bridge lauschen lassen (meist `172.17.0.1`) und die Firewall so lassen, dass der Port von außen nicht erreichbar ist.

---

## 7. Firewall

Liefert der Server schon Seiten über 80/443 aus, ist **nichts** zu tun. Sonst nur die fehlende Regel ergänzen, nie den ganzen Regelsatz ersetzen:

| Firewall | Ergänzen |
|---|---|
| nftables (eigene `/etc/nftables.conf`) | in der `input`-Kette die Zeile `tcp dport { 80, 443 } accept` ergänzen, dann `sudo nft -c -f /etc/nftables.conf && sudo systemctl reload nftables` |
| ufw | `sudo ufw allow 80,443/tcp` |
| firewalld | `sudo firewall-cmd --permanent --add-service=http --add-service=https && sudo firewall-cmd --reload` |
| Cloud-Sicherheitsgruppe | dort TCP 80 und 443 freigeben |

Backend-Ports (9080) bleiben nur auf 127.0.0.1 und werden **nicht** freigegeben.

---

## 8. TLS-Zertifikat

Zeigt [2.5](#25-zertifikate), dass `www.ppcshop.online` schon im Zertifikat steht, ist nichts zu tun.

Sonst mit certbot (Fall 1, 2 und Fall 3 mit A/B). Erst prüfen, ob der Name in ein vorhandenes Zertifikat gehört oder ein eigenes bekommt:

```bash
sudo certbot certificates
# eigenes Zertifikat (empfohlen, berührt die anderen nicht):
sudo certbot --nginx  -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
sudo certbot --apache -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
sudo certbot renew --dry-run
```

Nur einen der beiden `certbot`-Befehle ausführen. Wo `--redirect` eine vorhandene Seite umschreiben würde, die schon auf HTTPS umleitet, die Option weglassen. In Fall 4 holt sedat das Zertifikat selbst ([Installation 6.7](installation.md#67-zertifikat-holen-acme-dns-01)).

HTTP/2 und HSTS wie in [Installation 4.4](installation.md#44-http2-und-hsts-nach-erfolgreichem-tls) bzw. [5.4](installation.md#54-http2-und-hsts-nach-erfolgreichem-tls), falls die Seite sie noch nicht hat. Auf **Debian 12** (nginx 1.22) gibt es `http2 on;` noch nicht: dort `listen 443 ssl http2;` schreiben.

---

## 9. Umzug einer älteren Installation aus /srv

Bis Doku-Version 0.3.1 lag der Klon unter `/srv/ppcshop-seal`. Umziehen nach `/opt/ppcshop-seal`:

```bash
sudo systemctl stop ppcshop-seal-abgleich.timer
sudo mv /srv/ppcshop-seal /opt/ppcshop-seal
sudo usermod -d /opt/ppcshop-seal seal-sync
# Pfade in Abgleich-Unit und Webserver-Konfiguration umstellen
sudo grep -rl '/srv/ppcshop-seal' /etc/systemd/system /etc/nginx /etc/apache2 2>/dev/null \
  | xargs -r sudo sed -i 's#/srv/ppcshop-seal#/opt/ppcshop-seal#g'
sudo grep -rn '/srv/ppcshop-seal' /etc 2>/dev/null          # sollte leer sein
sudo systemctl daemon-reload
sudo nginx -t && sudo systemctl reload nginx                     # bzw.
# sudo apachectl configtest && sudo systemctl reload apache2
sudo systemctl start ppcshop-seal-abgleich.service
sudo systemctl start ppcshop-seal-abgleich.timer
curl -sI https://www.ppcshop.online/seal/README.md | head -1
```

Zwischen `mv` und dem Reload des Webservers liefert `/seal/` kurz 404; im Zweifel in ein ruhiges Zeitfenster legen. Zurück: dieselben Schritte mit vertauschten Pfaden.

---

## 10. Abnahme

1. Prüfungen aus [Installation 7](installation.md#7-abnahme) von einem anderen Rechner und auf dem Server.
2. Andere Seiten: die Schleife aus [2.7](#27-andere-seiten-stand-vorher-festhalten) erneut ausführen; die Statuscodes müssen gleich sein wie vorher.
3. Keine neuen fehlgeschlagenen Dienste: `systemctl --failed` mit [2.1](#21-system) vergleichen.
4. Erster Abgleich gelaufen: `journalctl -u ppcshop-seal-abgleich.service -n 5 --no-pager`.

Checkliste zusätzlich zu Installation 7:

- [ ] Anmeldung als `ppcshop` mit SSH-Schlüssel, `sudo` geht
- [ ] Klon unter `/opt/ppcshop-seal`, Eigentümer `seal-sync`
- [ ] Programme (falls Variante C) unter `/usr/local/bin`
- [ ] andere Seiten unverändert erreichbar
- [ ] Firewall nur ergänzt, nicht ersetzt
- [ ] Sicherung `/root/vor-ppcshop-seal-<Datum>.tar.gz` vorhanden

---

## 11. Rückbau

Entfernt nur, was diese Prozedur angelegt hat:

```bash
sudo systemctl disable --now ppcshop-seal-abgleich.timer
sudo rm -f /etc/systemd/system/ppcshop-seal-abgleich.{service,timer}
sudo systemctl daemon-reload

# nginx: include-Zeile aus der Seite entfernen bzw. eigene Seite abschalten
sudo rm -f /etc/nginx/sites-enabled/ppcshop-seal
sudo rm -f /etc/nginx/snippets/ppcshop-seal.conf /etc/nginx/conf.d/ppcshop-seal-map.conf
sudo nginx -t && sudo systemctl reload nginx

# Apache: Include-Zeile aus dem VirtualHost entfernen bzw. eigenen abschalten
# sudo a2dissite ppcshop-seal
# sudo rm -f /etc/apache2/conf-available/ppcshop-seal.conf
# sudo apachectl configtest && sudo systemctl reload apache2

# sedat (Fall 4): Pfad /seal aus sedat.toml entfernen, validieren, reload

sudo rm -rf /opt/ppcshop-seal
sudo userdel seal-sync
# den Admin-Benutzer ppcshop NICHT löschen: er gehört auch zu PPCShop
# Zertifikat nur löschen, wenn es eigens angelegt wurde:
# sudo certbot delete --cert-name www.ppcshop.online
```

Vor dem Löschen der `include`/`Include`-Dateien erst die Zeilen aus den Seiten entfernen, sonst lehnt `nginx -t` bzw. `configtest` die Konfiguration ab.

---

## 12. Übersicht: was dazukommt

| Pfad | Zweck | Fall |
|---|---|---|
| `/opt/ppcshop-seal/` | Klon des Repositorys (Eigentümer `seal-sync`) | alle |
| `/etc/systemd/system/ppcshop-seal-abgleich.{service,timer}` | Abgleich mit GitHub alle 15 min | alle |
| `/etc/nginx/conf.d/ppcshop-seal-map.conf` | Cache-Regel (`map`) | 1, 4/5 mit nginx |
| `/etc/nginx/snippets/ppcshop-seal.conf` | Locations `/seal`, `/seal/` | 1, 4 mit nginx |
| `/etc/nginx/sites-available/ppcshop-seal` | eigene Seite, nur wenn keine für den Namen da war | 1, 3, 4, 5 |
| `/etc/apache2/conf-available/ppcshop-seal.conf` | Alias und Rechte für `/seal/` (per `Include`) | 2, 4 mit Apache |
| `/etc/apache2/sites-available/ppcshop-seal.conf` | eigener VirtualHost, nur wenn keiner für den Namen da war | 2, 3 |
| `/etc/sedat/sedat.toml` | zusätzlicher Pfad `/seal` | 4 |
| `/opt/sedat/`, `/usr/local/bin/sedat` | Quellcode und Programm, nur wenn sedat neu dazukommt | 3 (C) |
| Benutzer `ppcshop` | Admin-Benutzer mit `sudo` (auch für PPCShop), nur wenn noch nicht vorhanden | alle |
| `/root/vor-ppcshop-seal-<Datum>.tar.gz` | Sicherung vor dem Eingriff | alle |
