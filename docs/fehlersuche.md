# Fehlersuche

**Deutsch** · [English](../en/docs/fehlersuche.md)

Systematische Fehlersuche für den Siegel-Webserver aus der [Installation](installation.md) (Varianten A nginx, B Apache, C sedat). Vorgehen: von außen nach innen, Schicht für Schicht. Zum geordneten Neustart: [Neustart](neustart.md).

## Inhalt

1. [Schnellcheck (2 Minuten)](#1-schnellcheck-2-minuten)
2. [DNS](#2-dns)
3. [Netz und Firewall](#3-netz-und-firewall)
4. [Dienst läuft nicht](#4-dienst-läuft-nicht)
5. [TLS und Zertifikat](#5-tls-und-zertifikat)
6. [Abgleich mit GitHub](#6-abgleich-mit-github)
7. [HTTP-Fehlercodes](#7-http-fehlercodes)
8. [Variante C: sedat](#8-variante-c-sedat)
9. [System: Platte, Speicher, Uhrzeit](#9-system-platte-speicher-uhrzeit)
10. [Wo stehen die Logs?](#10-wo-stehen-die-logs)
11. [Infos für eine Fehlermeldung sammeln](#11-infos-für-eine-fehlermeldung-sammeln)

---

## 1. Schnellcheck (2 Minuten)

Von außen (eigener Rechner):

```bash
dig +short A www.ppcshop.online
curl -sv https://www.ppcshop.online/seal/README.md -o /dev/null 2>&1 | grep -E '^(\*|<) ' | head -20
```

Auf dem Server:

```bash
systemctl --failed
sudo ss -tlnp | grep -E ':(80|443|9080|8080)\b'
systemctl status nginx apache2 sedat --no-pager 2>/dev/null | grep -E '●|Active:'
journalctl -p err -b --no-pager | tail -30
df -h / /var ; free -m
timedatectl | grep synchronized
```

| Ergebnis | Weiter bei |
|---|---|
| `dig` liefert nichts oder falsche IP | [2. DNS](#2-dns) |
| `curl` hängt / „Connection timed out“ | [3. Netz und Firewall](#3-netz-und-firewall) |
| „Connection refused“ | [4. Dienst läuft nicht](#4-dienst-läuft-nicht) |
| Zertifikatsfehler | [5. TLS](#5-tls-und-zertifikat) |
| Antwort kommt, aber 403/404/502/… | [7. HTTP-Fehlercodes](#7-http-fehlercodes) |
| Seite da, aber neue Siegel fehlen | [6. Abgleich](#6-abgleich-mit-github) |

---

## 2. DNS

```bash
dig +short A    www.ppcshop.online @1.1.1.1
dig +short AAAA www.ppcshop.online @1.1.1.1
curl -s -4 https://ifconfig.co ; curl -s -6 https://ifconfig.co     # auf dem Server: eigene öffentliche IP
```

* IP stimmt nicht: Eintrag beim DNS-Anbieter korrigieren, TTL abwarten.
* `AAAA` zeigt auf eine Adresse, die der Server nicht hat: IPv6-Clients laufen ins Leere, IPv4 geht. `AAAA` löschen oder IPv6 am Server einrichten. Auch certbot (HTTP-01) bevorzugt IPv6 und schlägt dann fehl.

---

## 3. Netz und Firewall

```bash
sudo nft list ruleset
sudo ss -tlnp
```

| Symptom | Ursache / Abhilfe |
|---|---|
| Timeout von außen, lokal `curl http://127.0.0.1` geht | Port 80/443 nicht in `/etc/nftables.conf` oder Cloud-Firewall des Anbieters sperrt. Regeln ergänzen, `sudo nft -c -f /etc/nftables.conf && sudo systemctl reload nftables` |
| SSH nach Firewall-Änderung gesperrt | Über die Konsole des Anbieters anmelden, `sudo nft flush ruleset` (öffnet alles bis zum nächsten Laden), Regeln korrigieren |
| SSH zeitweise abgewiesen | Ratenbegrenzung `limit rate 15/minute` greift (viele Verbindungen, Skripte, Scanner). Kurz warten oder Wert erhöhen |
| `nftables.service` failed | Syntaxfehler: `sudo nft -c -f /etc/nftables.conf` zeigt Zeile |

Test von außen, ob der Port offen ist:

```bash
nc -vz www.ppcshop.online 443
```

---

## 4. Dienst läuft nicht

```bash
systemctl status <dienst> --no-pager -l
journalctl -u <dienst> -b --no-pager | tail -50
```

### nginx

```bash
sudo nginx -t
```

| Meldung | Ursache / Abhilfe |
|---|---|
| `bind() to 0.0.0.0:80 failed (98: Address already in use)` | anderer Dienst auf Port 80 (Apache, sedat, alte nginx-Instanz). `sudo ss -tlnp 'sport = :80'` zeigt wer. Pro Server nur eine Variante |
| `duplicate default server` / `conflicting server name` | `/etc/nginx/sites-enabled/default` noch da oder Seite doppelt verlinkt: `ls -l /etc/nginx/sites-enabled/` |
| `cannot load certificate "/etc/letsencrypt/live/…"` | Zertifikat fehlt/abgelaufen/gelöscht: `sudo certbot certificates`, ggf. `sudo certbot --nginx -d www.ppcshop.online` |
| `unknown directive "http2"` | sehr alte nginx-Version; Debian 13 hat eine passende. Sonst `listen 443 ssl http2;` schreiben |
| `"map" directive is not allowed here` | `map` steht innerhalb von `server {}`; muss außerhalb stehen (oben in der Datei) |

### Apache

```bash
sudo apachectl configtest
sudo apachectl -S          # welche VirtualHosts auf welchem Port
sudo apachectl -M | grep -E 'headers|alias|remoteip|http2|ssl'
```

| Meldung | Ursache / Abhilfe |
|---|---|
| `Invalid command 'Header'` | `sudo a2enmod headers && sudo systemctl restart apache2` |
| `Invalid command 'RemoteIPProxyProtocol'` | `sudo a2enmod remoteip` (Variante C) |
| `(98)Address already in use: AH00072: make_sock could not bind to address [::]:80` | anderer Dienst auf Port 80; in Variante C `ports.conf` prüfen (nur `Listen 127.0.0.1:9080`) |
| `AH00558: Could not reliably determine the server's fully qualified domain name` | nur Warnung. Abhilfe: `echo 'ServerName localhost' \| sudo tee /etc/apache2/conf-available/servername.conf && sudo a2enconf servername` |
| `The mpm module (prefork.c) is not supported by mod_http2` | `sudo a2dismod mpm_prefork && sudo a2enmod mpm_event && sudo systemctl restart apache2` (nur ohne mod_php) |

### Allgemein

* Dienst startet nach Neustart nicht: `systemctl is-enabled <dienst>`; falls `disabled`: `sudo systemctl enable <dienst>`.
* Dienst wird ständig neu gestartet: `systemctl show <dienst> -p NRestarts`, Ursache im Journal davor.

---

## 5. TLS und Zertifikat

```bash
echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

| Symptom | Ursache / Abhilfe |
|---|---|
| `certificate has expired` | Erneuerung lief nicht. A/B: `sudo certbot renew` und `journalctl -u certbot`; C: [8. sedat, ACME](#acme) |
| Name passt nicht (`subjectAltName` ohne `www.ppcshop.online`) | falsches Zertifikat oder falscher VirtualHost/`server_name`. nginx: `sudo nginx -T \| grep -n server_name`; Apache: `sudo apachectl -S` |
| Aussteller enthält „STAGING“ | Variante C noch auf `directory = "staging"`: auf `production` stellen, `systemctl restart sedat`, TXT neu setzen |
| `unable to get local issuer certificate` | Kette unvollständig. A/B: `fullchain.pem` statt `cert.pem` verwenden (certbot macht das richtig, wenn nicht von Hand geändert) |

### certbot (Variante A, B)

```bash
sudo certbot certificates
sudo certbot renew --dry-run
systemctl list-timers certbot.timer
journalctl -u certbot -n 50 --no-pager
sudo tail -50 /var/log/letsencrypt/letsencrypt.log
```

| Fehler | Ursache / Abhilfe |
|---|---|
| `Timeout during connect (likely firewall problem)` | Port 80 von außen zu (Firewall, Cloud) |
| `Invalid response from http://…/.well-known/acme-challenge/…: 404` | Apache: die Sperre für versteckte Dateien darf `/.well-known/` nicht erfassen (`RedirectMatch 404 "/\.(?!well-known/)"`); falsche Seite antwortet (`apachectl -S`); `AAAA` zeigt woanders hin |
| `too many certificates already issued` | Let's-Encrypt-Rate-Limit. Warten (bis 7 Tage); zum Üben `--staging` verwenden |
| Erneuerung ok, Browser zeigt altes Zertifikat | Webserver nicht neu geladen. certbot lädt nginx/Apache selbst neu; sonst `sudo systemctl reload nginx` bzw. `apache2` |

---

## 6. Abgleich mit GitHub

```bash
systemctl status ppcshop-seal-abgleich.service --no-pager
journalctl -u ppcshop-seal-abgleich.service -n 50 --no-pager
systemctl list-timers ppcshop-seal-abgleich.timer
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
sudo -u seal-sync git -C /opt/ppcshop-seal ls-remote origin main
```

| Meldung | Ursache / Abhilfe |
|---|---|
| `Could not resolve host: github.com` | DNS des Servers: `resolvectl status` bzw. `/etc/resolv.conf` |
| `Failed to connect to github.com port 443` | ausgehender Verkehr gesperrt (Firewall des Anbieters, Proxy). Die `output`-Kette in `/etc/nftables.conf` lässt alles zu |
| `fatal: Not possible to fast-forward, aborting.` | **Auf GitHub wurde die Historie umgeschrieben** oder lokal wurde etwas committet. Das darf bei diesem Repository nicht vorkommen (die Siegel bilden eine öffentliche Kette). **Nicht** einfach zurücksetzen: zuerst klären, was passiert ist (`git log --oneline main..origin/main` und `origin/main..main`), Vorfall dokumentieren, Prüfung mit `ppc-verify` durchführen. Erst danach ggf. neu klonen |
| `error: Your local changes … would be overwritten` | Jemand hat Dateien im Klon geändert. `sudo -u seal-sync git -C /opt/ppcshop-seal status` und `diff` ansehen, Ursache klären, dann `sudo -u seal-sync git -C /opt/ppcshop-seal checkout -- .` |
| `detected dubious ownership in repository` | Klon gehört nicht `seal-sync`: `sudo chown -R seal-sync:seal-sync /opt/ppcshop-seal` |
| `Read-only file system` | `ReadWritePaths` in der Unit passt nicht zum Pfad |
| Lauf ok, aber kein neues Siegel | Liegt es auf GitHub? `ls-remote` mit `log -1 origin/main` vergleichen. Wenn auf GitHub auch nichts: Problem beim täglichen Lauf auf der App-VM (`journalctl -u ppc-siegel`, PPCShop `docs/betrieb-siegel.md`) |

Seite zeigt alten Stand, obwohl der Klon aktuell ist: Browser-Cache (`index.html` wird mit `no-cache` ausgeliefert, also mit Strg+F5 neu laden) oder ein vorgeschalteter Cache/CDN.

---

## 7. HTTP-Fehlercodes

Zuerst feststellen, **wer** antwortet:

```bash
curl -sI https://www.ppcshop.online/seal/ | grep -iE '^(HTTP|server|x-request-id)'
```

`server: nginx` oder `server: Apache` → Webserver; ein Header `x-request-id` → durch sedat gelaufen (Variante C).

| Code | Typische Ursache | Abhilfe |
|---|---|---|
| **301/302 im Kreis** | doppelte Umleitung HTTP→HTTPS (z. B. von Hand und von certbot) | Konfiguration auf eine Umleitung reduzieren |
| **403** auf `/seal/` | kein `index.html` (Stufe 0, vor dem ersten Siegel) | erwartet; sonst Rechte prüfen (unten) |
| **403** auf Dateien | Rechte: `namei -l /opt/ppcshop-seal/README.md` (jeder Ordner braucht `x` für andere); Apache: `<Directory>`-Block mit `Require all granted` fehlt | `sudo chmod 0755 /opt /opt/ppcshop-seal` |
| **404** | falscher Pfad (`alias` braucht in nginx den abschließenden `/` auf **beiden** Seiten); Datei noch nicht abgeglichen; Host-Header passt zu keinem `server_name`/`ServerName` und die Anfrage landet woanders | `ls /opt/ppcshop-seal/…`; nginx: `sudo nginx -T \| grep -A3 'location /seal/'` |
| **404** auf `.git/…` | gewollt | – |
| **400** „broken header“ / „bad request“ | PROXY-Protocol passt nicht zusammen (Variante C) | [8. sedat](#proxy-protocol) |
| **421** | Host/SNI passt zu keiner sedat-Route | `host` in `[[routes.hosts]]` prüfen |
| **429** | Ratenbegrenzung von sedat | [8. sedat, Sperren](#sperren-bans-und-429) |
| **502** | Backend nicht erreichbar (Variante C) | `sudo ss -tlnp \| grep 9080`, Backend starten |
| **504** | Backend antwortet zu langsam | Backend-Log, `request_timeout_secs` |
| Seite ohne Formatierung | Content-Security-Policy blockt etwas | Browser-Konsole (F12) zeigt, welche Regel; CSP gezielt lockern |
| JSON wird heruntergeladen statt angezeigt / falscher Typ | `types`-Block (nginx) bzw. `AddType` (Apache) fehlt | `curl -sI …/seal-000001.json \| grep -i content-type` |

Hilfreich: Logs der Seite live mitlesen und dabei die Anfrage wiederholen:

```bash
sudo tail -f /var/log/nginx/ppcshop-seal.{access,error}.log
sudo tail -f /var/log/apache2/ppcshop-seal.{access,error}.log
```

---

## 8. Variante C: sedat

Erste Schritte:

```bash
systemctl status sedat --no-pager -l
journalctl -u sedat -b --no-pager | tail -80
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate
echo status   | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo selftest | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

`selftest` prüft Konfiguration, PROXY, Limits, TLS-Pfade, Allowlists, Landlock/seccomp und die Erreichbarkeit des Upstreams und meldet je Punkt PASS/FAIL. Maschinenlesbar: `echo 'selftest json' | …`.

Ist ein Admin-Token gesetzt, zuerst anmelden:

```bash
printf 'AUTH %s\nselftest\n' "$(sudo cat /var/lib/sedat/admin.token)" | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

### Start und Dienst

| Symptom | Ursache / Abhilfe |
|---|---|
| `systemctl start sedat` hängt und bricht nach Zeit ab | Unit ist `Type=notify`; sedat ab 0.2.3 meldet `READY=1`. Ältere Version → aktualisieren. Sonst Journal lesen: meist Fehler vor dem Bereitmelden (Konfiguration, Bind) |
| `Address already in use` auf 80/443 | nginx/Apache lauschen noch öffentlich. Variante C: Backend nur auf `127.0.0.1:9080` (`sites-enabled/default` bei nginx gelöscht? `ports.conf` bei Apache?) |
| `Permission denied` beim Bind | Unit ohne `AmbientCapabilities=CAP_NET_BIND_SERVICE` oder geändert. Mit `deploy/sedat.service` aus dem sedat-Repository vergleichen |
| Admin-Socket fehlt / `Connection refused` auf dem Socket | Pfad in `admin_socket` ≠ verwendeter Pfad; `/run/sedat` gibt es nur bei laufendem Dienst (`RuntimeDirectory=sedat`). Socket liegt unter Landlock: unter `state_dir` oder `/run/sedat` ablegen (ab 0.2.3) |
| `ERR not_ready` bei `ready` | Konfiguration wurde per Reload geändert, braucht aber Restart (`restart_required=…` in `status`): `sudo systemctl restart sedat` |
| Fehler zu Landlock/seccomp | Kernel ohne Landlock → `auto` fällt zurück. Nur zum Eingrenzen kurz `landlock = "off"` / `seccomp = "off"` setzen, Restart, danach wieder `auto` |
| Dienst wird vom System beendet (`oom-kill`) | `MemoryMax=512M` in der Unit zu klein für `max_connections`. Formeln in sedat `docs/OPERATIONS.md` („Sizing“); Unit-Override mit `sudo systemctl edit sedat` |

### Bauen

| Symptom | Abhilfe |
|---|---|
| `cargo build` bricht ab mit „killed“ / `signal: 9` | zu wenig RAM. Swap anlegen: `sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile`, danach `cargo build --release -j1` |
| Fehler beim Bau von `aws-lc-sys` | `cmake` oder Compiler fehlt: `sudo apt install build-essential cmake pkg-config` |
| `requires rustc 1.xx or newer` | `rustup update stable` |
| `cargo: command not found` | `source "$HOME/.cargo/env"` (bzw. neu anmelden) |

### PROXY Protocol

sedat schickt dem Backend mit `outbound = "v2"` einen PROXY-Kopf voran. Beide Seiten müssen übereinstimmen:

| Symptom | Ursache | Abhilfe |
|---|---|---|
| nginx-Errorlog: `broken header: "…"`; Apache trennt die Verbindung ohne Antwort (`curl: (52) Empty reply from server`) | Backend erwartet PROXY, bekommt keinen (z. B. Direkttest mit `curl` ohne `--haproxy-protocol`) | über sedat testen (`http://127.0.0.1:8080` mit Host-Header) oder `curl --haproxy-protocol …` |
| Antwort 400 vom Backend, im Log Binärzeichen am Anfang der Anfrage | sedat sendet PROXY, Backend erwartet keinen (`proxy_protocol` bei `listen` bzw. `RemoteIPProxyProtocol On` fehlt) | Backend ergänzen **oder** in sedat `outbound = "off"` und Restart |
| Im Backend-Log steht überall `127.0.0.1` als Client | `real_ip_header proxy_protocol` / `set_real_ip_from 127.0.0.1` (nginx) bzw. `mod_remoteip` fehlt | ergänzen |

### Routing

| Symptom | Abhilfe |
|---|---|
| 404/421 von sedat (mit `x-request-id`) | Host passt zu keiner Route: `host = "www.ppcshop.online"` genau so wie im Browser. Für `ppcshop.online` ohne `www` eine zweite `[[routes.hosts]]` anlegen (und in `acme.domains` aufnehmen) |
| 502, `upstreams` zeigt den Upstream als unhealthy | Backend läuft nicht oder lauscht woanders: `sudo ss -tlnp \| grep 9080` |
| 502 trotz laufendem Backend | `upstream_allowlist` passt nicht zur Upstream-Adresse (z. B. `localhost` löst auf `::1` auf). Upstream als `http://127.0.0.1:9080` schreiben |

### ACME

| Symptom | Ursache / Abhilfe |
|---|---|
| Kein Zertifikat, Log „challenge timeout“ | TXT nicht rechtzeitig öffentlich. `dig +short TXT _acme-challenge.www.ppcshop.online @1.1.1.1`; `dns_propagation_wait_secs` erhöhen (z. B. 600), Restart |
| TXT-Wert passt nicht | alter Wert vom vorigen Versuch steht noch im DNS; alte TXT löschen, nur den aktuellen aus `/var/lib/sedat/acme-dns-challenge.txt` eintragen |
| Änderung an `[acme]` wirkt nicht | ACME erstmals einschalten und `directory` wechseln braucht **Restart**, nicht Reload |
| Staging ok, Production schlägt fehl | Rate-Limit der CA, oder noch `staging` eingetragen, oder Restart vergessen |
| Zertifikat läuft bald ab | Mit `dns_provider = "file"` braucht jede Erneuerung einen neuen TXT von Hand. `echo cert \| …` zeigt die Laufzeit; Journal zeigt den neuen TXT-Wert. Dauerhaft: `cloudflare` oder `webhook` |

Mehr: sedat `docs/ACME_DNS01.md` (Abschnitt „Troubleshooting“) und `docs/ACME_DNS01_AUSFUEHRLICH.md`.

### Sperren (Bans) und 429

sedat sperrt IPs nach Angriffsmustern sofort (`ban_on_attack_strikes = 1`) und nach wiederholter Überschreitung der Rate (`ban_after_rate_limit_strikes`) für `ban_duration_secs`.

```bash
echo bans | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo 'unban 203.0.113.50' | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
sudo grep -E 'ip_ban|proxy_deny' /var/lib/sedat/audit.jsonl | tail -20
echo metrics | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock | grep -E 'sedat_(proxy_deny|rate_limited|ban)'
```

Eigene IP gesperrt (z. B. durch einen Scanner-Test): `unban`, danach Grund im Audit-Log ansehen (`reason`: `path_traversal`, `smuggling`, `header_bomb`, …).

---

## 9. System: Platte, Speicher, Uhrzeit

| Prüfen | Befehl | Abhilfe |
|---|---|---|
| Platte voll | `df -h`, `sudo du -xh /var \| sort -h \| tail` | `sudo journalctl --vacuum-size=200M`, alte Logs in `/var/log`, `sudo apt clean`; Variante C: `cargo clean` in `/opt/sedat` (spart mehrere GB) |
| Speicher | `free -m`, `journalctl -k \| grep -i oom` | Swap, größere VM, `max_connections` senken |
| Uhrzeit | `timedatectl` | `sudo systemctl restart systemd-timesyncd`; ausgehend UDP 123 muss erlaubt sein |
| Ausstehender Neustart | `sudo needrestart -k`, `ls /var/run/reboot-required` | [Neustart](neustart.md#4-rechner-neu-starten) |
| Updates hängen | `sudo journalctl -u unattended-upgrades`, `/var/log/unattended-upgrades/` | `sudo dpkg --configure -a`, `sudo apt -f install` |

---

## 10. Wo stehen die Logs?

| Was | Ort |
|---|---|
| Alle Dienste, seit dem letzten Start | `journalctl -b`, nur Fehler `journalctl -p err -b` |
| Abgleich | `journalctl -u ppcshop-seal-abgleich.service` |
| nginx | `/var/log/nginx/ppcshop-seal.access.log`, `…error.log`, `/var/log/nginx/error.log`, `journalctl -u nginx` |
| Apache | `/var/log/apache2/ppcshop-seal.access.log`, `…error.log`, `/var/log/apache2/error.log`, `journalctl -u apache2` |
| certbot | `/var/log/letsencrypt/letsencrypt.log`, `journalctl -u certbot` |
| sedat | `journalctl -u sedat`; Audit (JSON je Zeile): `/var/lib/sedat/audit.jsonl` |
| Firewall-Abweisungen | werden nicht protokolliert; zum Eingrenzen in der `input`-Kette vor dem Ende `log prefix "nft-drop: " limit rate 5/minute` einfügen, dann `journalctl -k \| grep nft-drop` |
| SSH | `journalctl -u ssh` |

Mehr Details aus sedat: in `/etc/sedat/sedat.toml` `[logging] level = "debug"`, Reload, Fehler nachstellen, danach wieder `info`.

---

## 11. Infos für eine Fehlermeldung sammeln

```bash
{
  date; hostnamectl; uptime
  systemctl --failed
  sudo ss -tlnp
  systemctl status nginx apache2 sedat ppcshop-seal-abgleich.service --no-pager 2>/dev/null
  journalctl -p warning -b --no-pager | tail -100
  sudo -u seal-sync git -C /opt/ppcshop-seal status -sb
  sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
  /usr/local/bin/sedat --version 2>/dev/null
  nginx -v 2>&1; apache2 -v 2>/dev/null
} > /tmp/seal-diagnose.txt 2>&1
less /tmp/seal-diagnose.txt
```

Vor dem Weitergeben durchsehen: keine Tokens, Schlüssel oder Passwörter mitschicken (z. B. nicht `/etc/sedat/sedat.toml` ungeprüft anhängen, wenn dort ein `admin_token` steht).
