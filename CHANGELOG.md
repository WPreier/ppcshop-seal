# Changelog

Alle nennenswerten Änderungen an Aufbau, Format und Beschreibung dieses Repositorys stehen hier. Die täglichen Siegel selbst werden **nicht** eingetragen: ihre Historie ist die Git-Historie und die Liste in `index.html`.

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [Semantic Versioning](https://semver.org/lang/de/) (siehe Abschnitt „Versionierung“ im README).

## [Unreleased]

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

[Unreleased]: https://github.com/WPreier/ppcshop-siegel/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/WPreier/ppcshop-siegel/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/WPreier/ppcshop-siegel/releases/tag/v0.1.0
