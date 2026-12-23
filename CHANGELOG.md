# Changelog

**Deutsch** · [English](en/CHANGELOG.md)

Alle nennenswerten Änderungen an Aufbau, Format und Beschreibung dieses Repositorys stehen hier. Die täglichen Siegel selbst werden **nicht** eingetragen: ihre Historie ist die Git-Historie und die Liste in `index.html`.

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [Semantic Versioning](https://semver.org/lang/de/) (siehe Abschnitt „Versionierung“ im README).

## [Unreleased]

## [0.5.0] – 2026-12-23

Alle Ordnernamen auf Englisch (Stufe 0, vor dem ersten Siegel und dem ersten Schlüssel).

### Geändert
- Ordner `schluessel/` → `keys/`, ebenso `en/schluessel/` → `en/keys/`. Verweise in README, Erklärseiten und `.gitattributes` angepasst.
- Ordner `web/texte/` → `web/texts/`; `web/bauen.py` liest die Texte von dort.

### Unverändert
- Dateinamen, auch `<id>.oeffentlich.json`, weil PPCShop diesen Namen festlegt.
- Pfade auf dem Webserver: `/seal/` und `/opt/ppcshop-seal` bleiben, an nginx, Apache und sedat ist nichts zu ändern.

## [0.4.3] – 2026-12-23

### Geändert
- Die Siegelliste gibt es ab PPCShop 0.8.29 auf Deutsch (`index.html`), Englisch (`index.en.html`) und in weiteren Sprachen. Jede Erklärseite unter `web/` verlinkt die Liste in ihrer Sprache; der Hinweis „nur auf Deutsch“ und die Übersetzung der Spaltenüberschriften entfallen.
- README: Siegelliste je Sprache beschrieben.

## [0.4.2] – 2026-12-23

### Hinzugefügt
- `en/`: englische Fassung aller Dokumente (README, CHANGELOG, `schluessel/README.md` und alle Anleitungen unter `docs/`), gegenseitig verlinkt. Befehle und Konfigurationen sind gleich, nur Kommentare und Platzhalter sind übersetzt.
- `web/`: Erklärseite zu den Siegeln in 22 Sprachen mit Sprachauswahl und Umschalter (EU-Amtssprachen mit mehr als 1 Million Muttersprachlern ohne Griechisch und Bulgarisch, dazu Katalanisch und Galicisch). Nur HTML und CSS, kein JavaScript. Maschinell übersetzt, noch nicht von Muttersprachlern geprüft.
- `web/bauen.py`: baut die Seiten aus `web/texte/<code>.json` und prüft mit `--pruefen` Texte, Seiten, Sprachpaare und Links.
- README: Abschnitt „Sprachen“.

### Geändert
- `.gitattributes`: Zeilenende LF auch für `web/`.

## [0.4.1] – 2026-12-10

### Geändert
- Admin-Benutzer in der Installation: `seal` → `ppcshop`. Derselbe Benutzer wird künftig auch vom eigentlichen PPCShop verwendet; der Systembenutzer `seal-sync` für den Klon bleibt.
- `docs/installation-bestehender-server.md`: neuer Abschnitt 5.1 „Admin-Benutzer `ppcshop`“ (anlegen falls nötig, `sudo`, SSH-Schlüssel, `AllowUsers` prüfen); Rückbau löscht `ppcshop` nicht.

### Hinzugefügt
- `docs/installation-kmbhelp.md`: Ablauf für den bestehenden Server kmbhelp (Debian 13, nginx, ufw, certbot) mit eigener nginx-Seite und eigenem Zertifikat für `www.ppcshop.online`, ohne KMBHelp zu berühren.

## [0.4.0] – 2026-12-10

### Hinzugefügt
- `docs/installation-bestehender-server.md`: Prozedur für die Installation auf einem bestehenden Server. Bestandsaufnahme (Ports, vorhandene Seiten, Firewall, Zertifikate, Reste), fünf Fälle (nginx, Apache, Ports frei, sedat vorn, anderer Proxy vorn) mit Einbinden per `include`/`Include` statt neuer Seite, Firewall nur ergänzen statt ersetzen, Sicherung vorher, Umzug einer Installation aus `/srv/ppcshop-seal`, Abnahme mit Vergleich der anderen Seiten, Rückbau.
- Feste Verzeichnisregel in `docs/installation.md` und README: Installationsverzeichnis immer unter `/opt/<name>`, Programme immer in `/usr/local/bin`.

### Geändert
- Klon des Repositorys auf dem Webserver: `/srv/ppcshop-seal` → `/opt/ppcshop-seal` (Installation, Abgleich-Unit, nginx/Apache-Konfiguration, Neustart, Fehlersuche). Bestehende Installationen: siehe Abschnitt 9 der neuen Prozedur.

## [0.3.1] – 2026-12-10

Abgleich von Dokumentation und Repository-Stand, nur Korrekturen an Texten.

### Behoben
- Git-Tags `v0.2.0` und `v0.3.0` fehlten auf GitHub, obwohl das README je Version einen Tag zusagt; dadurch liefen die Vergleichslinks in diesem Changelog ins Leere. Die Tags sind auf den jeweiligen Versions-Commits (`642325c`, `37c9caf`) nachzutragen, `v0.3.1` nach dem Zusammenführen auf `main`.
- `docs/installation.md`: Antwort von `/seal/` in Stufe 0 einheitlich mit **403** angegeben (vorher teils „403 oder 404“; nginx und Apache liefern ohne `index.html` und ohne Verzeichnisliste 403, wie in `docs/fehlersuche.md` beschrieben).
- `docs/installation.md`, Übersicht der Dateien: `ppcshop-seal-le-ssl.conf` gehört nur zu Variante B (certbot), nicht zu C; `/etc/apache2/ports.conf` für Variante C mit Apache ergänzt.
- Ausrichtung von Kommentaren und Konfigurationszeilen, die bei der Umbenennung in 0.3.0 verrutscht war.

### Geändert
- README, Tabelle „Was hier liegt“: auch `docs/`, `VERSION`, `CHANGELOG.md`, `LICENSE` und `NOTICE` aufgeführt.

## [0.3.0] – 2026-12-10

Umbenennung „siegel“ → „seal“ in allen technischen Namen (vor dem ersten Siegel, Stufe 0).

### Geändert
- Repository-Name in der Doku: `ppcshop-siegel` → `ppcshop-seal` (GitHub-URLs, Klon `/srv/ppcshop-seal`, systemd-Units `ppcshop-seal-abgleich.*`, nginx-/Apache-Seiten und Logdateien).
- Ordner `siegel/` → `seal/`, Dateinamen `siegel-NNNNNN.json/.tsr` → `seal-NNNNNN.json/.tsr`.
- Web-Pfad `https://www.ppcshop.online/siegel/` → `/seal/`, Hostname `siegel-web` → `seal-web`.
- Admin-Benutzer in der Installation: `wolfgang` → `seal`.
- Systembenutzer, dem der Klon gehört: `siegel` → `seal-sync` (eigener Name, damit er nicht mit dem Admin-Benutzer `seal` zusammenfällt).

### Unverändert
- Namen, die PPCShop festlegt: `siegel-taeglich.sh`, `ppc-verify siegel`, Unit `ppc-siegel`, `docs/betrieb-siegel.md` und die Domänentrennung `"PPC-SIEGEL"` im Siegel-Hash.
- Deutscher Fließtext („Siegel“, „Tagessiegel“).

## [0.2.0] – 2026-12-10

### Hinzugefügt
- `docs/installation.md`: Installation des Siegel-Webservers ab frischem Debian 13 (Grundsystem, Firewall, SSH, automatische Updates, Klon unter `/srv/ppcshop-siegel` mit systemd-Timer zum Abgleich) in drei Varianten: nginx, Apache, sedat vorn mit nginx oder Apache auf 127.0.0.1 und PROXY Protocol v2. TLS über certbot bzw. ACME DNS-01 in sedat.
- `docs/neustart.md`: Reload/Restart je Dienst, Reihenfolge beim Hochfahren, Neustart des Rechners, Prüfung danach.
- `docs/fehlersuche.md`: Fehlersuche Schicht für Schicht, mit Tabellen zu typischen Meldungen und den Logs.
- README: Abschnitt „Webserver einrichten und betreiben“.

## [0.1.1] – 2026-12-10

### Hinzugefügt
- `LICENSE`: Apache License 2.0.
- `NOTICE` mit Copyright und Herstellerangaben (Wolfgang Preier, Pilgersdorf).
- README: Abschnitt „Lizenz und Hersteller“.

## [0.1.0] – 2026-12-10

Stufe 0: Repository vorbereitet, noch keine Siegel.

### Hinzugefügt
- `README.md` mit Zweck, Dateiaufbau, Prüfanleitung (`ppc-verify`, `openssl ts -verify`) und Verweisen auf das Verfahren in PPCShop.
- Ordner `siegel/` (leer, `.gitkeep`) und `schluessel/` mit Beschreibung des Schlüsselformats.
- `VERSION`, `CHANGELOG.md` und Abschnitt „Versionierung“ im README.
- `.gitattributes`: Siegel, Zeitstempel und Schlüssel werden von Git byte-genau gespeichert (keine Zeilenende-Umwandlung), damit Hashes und Signaturen auf jedem System stimmen.

### Geändert
- README: klargestellt, dass nur `index.html` bei jedem Lauf neu geschrieben wird; Siegel-, Zeitstempel- und Schlüsseldateien werden nie geändert.

[Unreleased]: https://github.com/WPreier/ppcshop-seal/compare/v0.5.0...HEAD
[0.5.0]: https://github.com/WPreier/ppcshop-seal/compare/v0.4.3...v0.5.0
[0.4.3]: https://github.com/WPreier/ppcshop-seal/compare/v0.4.2...v0.4.3
[0.4.2]: https://github.com/WPreier/ppcshop-seal/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/WPreier/ppcshop-seal/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/WPreier/ppcshop-seal/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/WPreier/ppcshop-seal/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/WPreier/ppcshop-seal/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/WPreier/ppcshop-seal/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/WPreier/ppcshop-seal/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/WPreier/ppcshop-seal/releases/tag/v0.1.0
