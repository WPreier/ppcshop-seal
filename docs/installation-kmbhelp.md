# Installation auf kmbhelp

**Deutsch** · [English](../en/docs/installation-kmbhelp.md)

Ablauf Schritt für Schritt, um die Siegel auf dem bestehenden Server **kmbhelp** unter `https://www.ppcshop.online/seal/` auszuliefern. Grundlage ist die allgemeine Prozedur [Installation auf einem bestehenden Server](installation-bestehender-server.md); hier ist sie auf kmbhelp zugeschnitten und auf einer Seite zusammengefasst.

**Annahmen über kmbhelp** (aus der KMBHelp-Betriebsdoku): Debian 13, **nginx** vorn mit certbot-Zertifikaten, Firewall **ufw**, KMBHelp selbst unter `/opt/kmbhelp`. Schritt 1 prüft das. Weicht etwas ab, in der allgemeinen Prozedur beim passenden Fall weitermachen (Abschnitt 3 dort).

**Was sich auf kmbhelp ändert:** Admin-Benutzer `ppcshop` (falls neu), Systembenutzer `seal-sync`, Klon `/opt/ppcshop-seal`, Abgleich-Timer, eine eigene nginx-Seite für `www.ppcshop.online` plus Zertifikat dafür. **Unverändert:** KMBHelp, seine nginx-Seite und sein Zertifikat, `/etc/ssh`, die Firewall-Regeln (sofern 80/443 schon offen sind).

Dauer: ca. 30 Minuten, davon das meiste Warten auf DNS. Kein Neustart von KMBHelp oder des Rechners nötig; nginx wird nur neu geladen (`reload`), laufende Verbindungen bleiben.

---

## 0. Vorher, am eigenen Rechner

DNS für `www.ppcshop.online` muss auf kmbhelp zeigen, **bevor** das Zertifikat geholt wird (Schritt 8):

```bash
dig +short A    www.ppcshop.online
dig +short AAAA www.ppcshop.online
dig +short A    <kmbhelp-hostname>        # muss dieselbe Adresse liefern
```

Zeigt `www.ppcshop.online` noch woanders hin (z. B. auf einen anderen Webserver des Shops), Schritte 1 bis 7 trotzdem ausführen und Schritt 8 erst nach der DNS-Umstellung.

Anmelden mit dem bisherigen Admin-Zugang:

```bash
ssh <bisheriger-admin>@<kmbhelp-hostname>
```

## 1. Bestandsaufnahme (nur lesen)

```bash
script -a ~/bestand-vor-ppcshop-seal-$(date +%F).txt     # Mitschnitt, am Ende "exit"
. /etc/os-release; echo "$PRETTY_NAME"                      # erwartet: Debian GNU/Linux 13 (trixie)
sudo ss -tlnp | grep -E ':(80|443|9080)\b'                  # erwartet: nginx auf 80 und 443
sudo nginx -T 2>/dev/null | grep -E 'server_name' | sort -u # vorhandene Namen
sudo nginx -T 2>/dev/null | grep -n 'ppcshop\|/seal'        # erwartet: leer
sudo ufw status verbose                                     # erwartet: aktiv, 80 und 443 (oder "Nginx Full") erlaubt
sudo certbot certificates                                   # Zertifikate von KMBHelp
id ppcshop; id seal-sync; ls -ld /opt /opt/ppcshop-seal /srv/ppcshop-seal 2>&1
df -h /opt
systemctl --failed --no-legend
```

Stand der KMBHelp-Seite merken (muss am Ende gleich sein):

```bash
curl -s -o /dev/null -w '%{http_code} KMBHelp\n' https://<kmbhelp-hostname>/
```

| Ergebnis weicht ab | Dann |
|---|---|
| `apache2` statt nginx auf 80/443 | allgemeine Prozedur, Fall 2 |
| `sedat` oder ein anderer Proxy auf 80/443 | allgemeine Prozedur, Fall 4 bzw. 5 |
| `server_name www.ppcshop.online` gibt es schon | in Schritt 6 statt der neuen Seite die Zeile `include snippets/ppcshop-seal.conf;` in deren 443-Block setzen (allgemeine Prozedur 6.1 c) |
| `/opt/ppcshop-seal` oder `/srv/ppcshop-seal` existiert | allgemeine Prozedur 2.6 bzw. 9 (Umzug) |
| ufw inaktiv oder 80/443 nicht erlaubt | Schritt 7 |

## 2. Sicherung

```bash
sudo tar -czf /root/vor-ppcshop-seal-$(date +%F).tar.gz --ignore-failed-read \
    /etc/nginx /etc/ufw /etc/letsencrypt /etc/systemd/system 2>/dev/null
sudo ls -l /root/vor-ppcshop-seal-*.tar.gz
```

## 3. Admin-Benutzer `ppcshop`

```bash
id ppcshop 2>/dev/null || sudo adduser ppcshop
sudo usermod -aG sudo ppcshop
sudo sshd -T | grep -iE '^(allowusers|allowgroups)'        # leer = keine Einschränkung
```

Steht dort `allowusers`/`allowgroups`, `ppcshop` in der betreffenden Datei unter `/etc/ssh/sshd_config.d/` ergänzen und `sudo sshd -t && sudo systemctl reload ssh`.

Am **eigenen Rechner**, in einem zweiten Fenster (die erste Sitzung offen lassen):

```bash
ssh-copy-id ppcshop@<kmbhelp-hostname>
ssh ppcshop@<kmbhelp-hostname> sudo -v && echo OK
```

Ab hier als `ppcshop` weiterarbeiten.

## 4. Pakete und Klon

```bash
sudo apt update
sudo apt install -y --no-upgrade git ca-certificates curl

id seal-sync 2>/dev/null || sudo useradd --system --home-dir /opt/ppcshop-seal --no-create-home \
    --shell /usr/sbin/nologin seal-sync
sudo install -d -o seal-sync -g seal-sync -m 0755 /opt/ppcshop-seal
sudo -u seal-sync git clone https://github.com/WPreier/ppcshop-seal.git /opt/ppcshop-seal
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
namei -l /opt/ppcshop-seal/README.md                       # jeder Ordner mit "x" für andere
```

Fehlt bei `/opt` das `x` für andere (KMBHelp könnte `/opt` enger gestellt haben): `sudo chmod o+x /opt`. `/opt/kmbhelp` selbst bleibt unberührt.

## 5. Abgleich mit GitHub (alle 15 Minuten)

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
systemctl status ppcshop-seal-abgleich.service --no-pager   # "status=0/SUCCESS"
systemctl list-timers ppcshop-seal-abgleich.timer
```

## 6. nginx: eigene Seite für www.ppcshop.online

Die KMBHelp-Seite und die Default-Seite bleiben, wie sie sind.

```bash
sudo tee /etc/nginx/conf.d/ppcshop-seal-map.conf >/dev/null <<'EOF'
# ppcshop-seal: Siegel und Zeitstempel ändern sich nie -> lange cachen
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}
EOF

sudo tee /etc/nginx/snippets/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: statische Siegel unter /seal/ (in einen server-Block einbinden)
location = /seal {
    return 301 /seal/;
}

location ^~ /seal/ {
    alias /opt/ppcshop-seal/;
    index index.html;
    autoindex off;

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
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
}
EOF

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
sudo nginx -t && sudo systemctl reload nginx
```

Prüfen (noch ohne TLS):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md | head -3          # 200
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/.git/config   # 404
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/              # 403 (noch kein index.html)
```

Meldet `nginx -t` „duplicate listen options“ oder einen doppelten `server_name`, steht der Name schon in einer anderen Seite (siehe Tabelle in Schritt 1).

## 7. Firewall (nur falls Schritt 1 es zeigte)

```bash
sudo ufw allow 80,443/tcp
sudo ufw status
```

Keine weiteren Ports öffnen. Liegt vor kmbhelp noch eine Firewall des Anbieters, dort TCP 80 und 443 prüfen.

## 8. Zertifikat für www.ppcshop.online

Erst, wenn Schritt 0 zeigt, dass DNS auf kmbhelp zeigt. Ein **eigenes** Zertifikat, das von KMBHelp bleibt unberührt:

```bash
sudo certbot --nginx -d www.ppcshop.online --cert-name www.ppcshop.online \
    -m admin@ppc.at --agree-tos --no-eff-email --redirect
sudo certbot certificates
sudo certbot renew --dry-run
```

certbot ergänzt in `/etc/nginx/sites-available/ppcshop-seal` den 443-Block und die Umleitung von HTTP auf HTTPS. HTTP/2 dazu: im neuen `listen 443 ssl`-Block die Zeile `http2 on;` ergänzen, dann `sudo nginx -t && sudo systemctl reload nginx`.

## 9. Abnahme

Vom **eigenen Rechner**:

```bash
curl -sI http://www.ppcshop.online/seal/ | head -3                                   # 301 auf https
curl -sI https://www.ppcshop.online/seal/README.md | head -10                       # 200, Cache-Control, HSTS
curl -s -o /dev/null -w '%{http_code}\n' https://www.ppcshop.online/seal/.git/config  # 404
curl -s -o /dev/null -w '%{http_code} KMBHelp\n' https://<kmbhelp-hostname>/          # wie in Schritt 1
```

Auf kmbhelp:

```bash
systemctl --failed --no-legend                              # wie in Schritt 1
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb       # "## main...origin/main"
journalctl -u ppcshop-seal-abgleich.service -n 5 --no-pager
exit                                                        # Mitschnitt aus Schritt 1 beenden
```

- [ ] Anmeldung als `ppcshop` mit Schlüssel, `sudo` geht
- [ ] `/opt/ppcshop-seal` gehört `seal-sync`, Abgleich-Timer läuft
- [ ] `https://www.ppcshop.online/seal/README.md` liefert 200, `.git` liefert 404
- [ ] Zertifikat für `www.ppcshop.online` gültig, `renew --dry-run` ok
- [ ] KMBHelp antwortet wie vorher

## Zurück

```bash
sudo systemctl disable --now ppcshop-seal-abgleich.timer
sudo rm -f /etc/systemd/system/ppcshop-seal-abgleich.{service,timer} && sudo systemctl daemon-reload
sudo rm -f /etc/nginx/sites-enabled/ppcshop-seal
sudo rm -f /etc/nginx/snippets/ppcshop-seal.conf /etc/nginx/conf.d/ppcshop-seal-map.conf
sudo nginx -t && sudo systemctl reload nginx
sudo rm -rf /opt/ppcshop-seal && sudo userdel seal-sync
# sudo certbot delete --cert-name www.ppcshop.online
# Benutzer ppcshop bleibt (gehört auch zu PPCShop)
```

Weiteres: [Neustart](neustart.md) · [Fehlersuche](fehlersuche.md)
