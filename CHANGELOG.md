# Changelog

Alle nennenswerten Änderungen an Aufbau, Format und Beschreibung dieses Repositorys stehen hier. Die täglichen Siegel selbst werden **nicht** eingetragen: ihre Historie ist die Git-Historie und die Liste in `index.html`.

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [Semantic Versioning](https://semver.org/lang/de/) (siehe Abschnitt „Versionierung“ im README).

## [Unreleased]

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

[Unreleased]: https://github.com/WPreier/ppcshop-seal/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/WPreier/ppcshop-seal/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/WPreier/ppcshop-seal/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/WPreier/ppcshop-seal/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/WPreier/ppcshop-seal/releases/tag/v0.1.0
