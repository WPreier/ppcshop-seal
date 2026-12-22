# Neustart: Dienste und Rechner

**Deutsch** · [English](../en/docs/neustart.md)

Wie der Siegel-Webserver geordnet neu gestartet wird, was beim Hochfahren automatisch passiert und wie man danach prüft, dass alles wieder läuft. Gilt für alle drei Varianten aus der [Installation](installation.md) (A nginx, B Apache, C sedat).

Bei Problemen: [Fehlersuche](fehlersuche.md).

## 1. Was beim Hochfahren automatisch startet

| Reihenfolge | Dienst | Variante | Hinweis |
|---|---|---|---|
| 1 | `systemd-timesyncd` | alle | Uhrzeit (TLS braucht sie) |
| 2 | `nftables` | alle | Firewall, vor dem Netz |
| 3 | `ssh` | alle | |
| 4 | `nginx` bzw. `apache2` | A, B, C | in C nur auf 127.0.0.1:9080 |
| 5 | `sedat` | C | `After=network-online.target`, `Restart=on-failure` |
| 6 | `ppcshop-seal-abgleich.timer` | alle | erster Abgleich 2 Minuten nach dem Start, holt verpasste Läufe nach (`Persistent=true`) |
| 6 | `certbot.timer` | A, B | Zertifikatserneuerung |
| 6 | `apt-daily-upgrade.timer` | alle | Sicherheitsupdates |

Alle sind mit `systemctl enable` eingetragen; nach einem Neustart ist keine Handarbeit nötig. Prüfen, dass das so ist:

```bash
systemctl is-enabled nftables ssh ppcshop-seal-abgleich.timer
systemctl is-enabled nginx      # Variante A, C (mit nginx)
systemctl is-enabled apache2    # Variante B, C (mit Apache)
systemctl is-enabled sedat      # Variante C
systemctl is-enabled certbot.timer   # Variante A, B
```

## 2. Reload oder Restart?

| Änderung | Befehl | Verbindungen |
|---|---|---|
| nginx-Konfiguration | `sudo nginx -t && sudo systemctl reload nginx` | bleiben bestehen |
| Apache-Konfiguration | `sudo apachectl configtest && sudo systemctl reload apache2` | bleiben bestehen (graceful) |
| Apache-Module (`a2enmod`), `ports.conf` | `sudo apachectl configtest && sudo systemctl restart apache2` | werden getrennt |
| sedat: Routen, Limits, Sperren, Header, statisches TLS | `sudo sedat --config /etc/sedat/sedat.toml --validate && sudo systemctl kill --kill-whom=main -s HUP sedat` (SIGHUP; die Unit hat kein `ExecReload`, `systemctl reload` geht daher nicht) oder `echo reload \| sudo socat - UNIX-CONNECT:/run/sedat/admin.sock` | bleiben bestehen |
| sedat: `listen*`, `[hardening]`, `metrics_listen`, ACME erstmals ein, `directory` staging→production | `sudo systemctl restart sedat` | werden getrennt |
| neues sedat-Programm | `sudo systemctl restart sedat` | werden getrennt |
| Abgleich-Unit geändert | `sudo systemctl daemon-reload` | – |
| Firewall-Regeln | `sudo nft -c -f /etc/nftables.conf && sudo systemctl reload nftables` | bestehende SSH-Sitzung bleibt |

Immer **zuerst prüfen** (`nginx -t`, `apachectl configtest`, `sedat --validate`), dann laden. Eine fehlerhafte Konfiguration lehnen nginx und Apache beim Reload ab und laufen mit der alten weiter; sedat lehnt ebenfalls ab („fail-closed“). Bei einem **Restart** mit fehlerhafter Konfiguration startet der Dienst dagegen nicht mehr.

sedat zeigt nach einem Reload an, ob noch ein Restart nötig ist:

```bash
echo status | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock    # restart_required=…
echo ready  | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock    # ERR not_ready = Restart nötig
```

## 3. Einzelne Dienste neu starten

### Variante A (nginx)

```bash
sudo nginx -t
sudo systemctl restart nginx
systemctl status nginx --no-pager
curl -sI https://www.ppcshop.online/seal/README.md | head -1
```

### Variante B (Apache)

```bash
sudo apachectl configtest
sudo systemctl restart apache2
systemctl status apache2 --no-pager
curl -sI https://www.ppcshop.online/seal/README.md | head -1
```

### Variante C (sedat + Backend)

Reihenfolge: **erst das Backend, dann sedat**. sedat würde zwar ohne Backend starten, liefert aber bis dahin 502.

```bash
# Backend (eines von beiden)
sudo nginx -t && sudo systemctl restart nginx
# sudo apachectl configtest && sudo systemctl restart apache2

# sedat
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate
sudo systemctl restart sedat
systemctl status sedat --no-pager
echo ready     | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo upstreams | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

Hinweis: Nach einem Restart von sedat sind die temporären IP-Sperren (Bans) weg, sofern keine geteilte Sperrliste (`ban_share_path`) eingerichtet ist. Das Zertifikat bleibt erhalten (liegt in `/var/lib/sedat`).

### Abgleich mit GitHub sofort ausführen

```bash
sudo systemctl start ppcshop-seal-abgleich.service
journalctl -u ppcshop-seal-abgleich.service -n 20 --no-pager
```

## 4. Rechner neu starten

### 4.1 Wann nötig

* nach einem Kernel-Update oder Update von `systemd`/`libc` (`needrestart` meldet es; ebenso die Datei `/var/run/reboot-required`, falls vorhanden),
* nach Änderungen an Firmware oder Hardware der VM.

```bash
sudo needrestart -k -r l      # zeigt, ob ein neuer Kernel wartet
ls /var/run/reboot-required 2>/dev/null
```

### 4.2 Guter Zeitpunkt

Nicht zwischen **02:00 und 02:45 Wiener Zeit**: Um 02:15 pusht der tägliche Siegellauf, der Abgleich holt es kurz danach. Ein Neustart in dieser Zeit schadet nicht (der Abgleich holt nach), verzögert aber die Veröffentlichung.

### 4.3 Ablauf

```bash
# 1. Vorher: Stand festhalten
systemctl --failed
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -1

# 2. Optional Konfiguration prüfen, damit nach dem Start nichts hängen bleibt
sudo nginx -t                    # A, C mit nginx
sudo apachectl configtest        # B, C mit Apache
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate   # C

# 3. Neustart
sudo systemctl reboot
```

Nach ein bis zwei Minuten wieder anmelden und Abschnitt 5 durchgehen.

Kommt der Server nicht zurück: über die Konsole des Anbieters/Hypervisors anmelden. Häufigste Ursache ist eine Firewall-Regel, die SSH sperrt (siehe [Fehlersuche](fehlersuche.md#3-netz-und-firewall)).

### 4.4 Herunterfahren

```bash
sudo systemctl poweroff
```

Beim nächsten Start holt der Abgleich-Timer verpasste Läufe nach. Siegel gehen nicht verloren: sie liegen auf GitHub; der Server ist nur eine Auslieferung.

## 5. Nach dem Neustart prüfen

```bash
uptime
systemctl --failed                                   # erwartet: 0 loaded units listed
timedatectl | grep synchronized                      # yes
sudo nft list ruleset | head -5                      # Firewall geladen
sudo ss -tlnp | grep -E ':(80|443|9080|8080)\b'
```

Erwartete Ports:

| Variante | Port 80 | Port 443 | 127.0.0.1:9080 | 127.0.0.1:8080 |
|---|---|---|---|---|
| A | nginx | nginx | – | – |
| B | apache2 | apache2 | – | – |
| C | sedat | sedat | nginx oder apache2 | sedat |

Dienste und Seite:

```bash
systemctl status nginx --no-pager      # bzw. apache2 / sedat
systemctl list-timers ppcshop-seal-abgleich.timer certbot.timer
curl -sI https://www.ppcshop.online/seal/README.md | head -1     # HTTP/2 200 bzw. HTTP/1.1 200
```

Nur Variante C zusätzlich:

```bash
echo health   | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo ready    | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo cert     | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo selftest | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

Nach spätestens etwa 3 Minuten:

```bash
journalctl -u ppcshop-seal-abgleich.service -b --no-pager | tail -5   # erfolgreicher Lauf seit Boot
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb                   # ## main...origin/main
```

Alles grün: fertig. Sonst weiter mit der [Fehlersuche](fehlersuche.md).
