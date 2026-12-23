# Changelog

[Deutsch](../CHANGELOG.md) · **English**

All notable changes to the structure, format and description of this repository are listed here. The daily seals themselves are **not** recorded: their history is the Git history and the list in `index.html`.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions according to [Semantic Versioning](https://semver.org/) (see section "Versioning" in the README).

## [Unreleased]

## [0.5.0] – 2026-12-23

All folder names in English (stage 0, before the first seal and the first key).

### Changed
- Folder `schluessel/` → `keys/`, likewise `en/schluessel/` → `en/keys/`. References in the README, the explanatory pages and `.gitattributes` adjusted.
- Folder `web/texte/` → `web/texts/`; `web/bauen.py` reads the texts from there.

### Unchanged
- File names, including `<id>.oeffentlich.json`, because PPCShop defines this name.
- Paths on the web server: `/seal/` and `/opt/ppcshop-seal` stay, nothing needs to be changed in nginx, Apache or sedat.

## [0.4.3] – 2026-12-23

### Changed
- From PPCShop 0.8.29 on, the list of seals is available in German (`index.html`), English (`index.en.html`) and further languages. Each explanatory page under `web/` links to the list in its own language; the note "in German only" and the translation of the column headings are gone.
- README: list of seals per language described.

## [0.4.2] – 2026-12-23

### Added
- `en/`: English version of all documents (README, CHANGELOG, `schluessel/README.md` and all guides under `docs/`), linked to each other. Commands and configurations are the same; only comments and placeholders are translated.
- `web/`: page explaining the seals in 22 languages with language selection and switcher (official EU languages with more than 1 million native speakers, without Greek and Bulgarian, plus Catalan and Galician). HTML and CSS only, no JavaScript. Translated by machine, not yet reviewed by native speakers.
- `web/bauen.py`: builds the pages from `web/texte/<code>.json` and, with `--pruefen`, checks texts, pages, language pairs and links.
- README: section "Languages".

### Changed
- `.gitattributes`: LF line endings for `web/` as well.

## [0.4.1] – 2026-12-10

### Changed
- Admin user in the installation: `seal` → `ppcshop`. The same user will in future also be used by PPCShop itself; the system user `seal-sync` for the clone stays.
- `docs/installation-bestehender-server.md`: new section 5.1 "Admin user `ppcshop`" (create if needed, `sudo`, SSH key, check `AllowUsers`); the removal does not delete `ppcshop`.

### Added
- `docs/installation-kmbhelp.md`: procedure for the existing server kmbhelp (Debian 13, nginx, ufw, certbot) with its own nginx site and its own certificate for `www.ppcshop.online`, without touching KMBHelp.

## [0.4.0] – 2026-12-10

### Added
- `docs/installation-bestehender-server.md`: procedure for the installation on an existing server. Inventory (ports, existing sites, firewall, certificates, leftovers), five cases (nginx, Apache, ports free, sedat in front, another proxy in front) with integration via `include`/`Include` instead of a new site, only adding to the firewall instead of replacing it, backup beforehand, moving an installation from `/srv/ppcshop-seal`, acceptance test comparing the other sites, removal.
- Fixed directory rule in `docs/installation.md` and README: installation directory always under `/opt/<name>`, programs always in `/usr/local/bin`.

### Changed
- Clone of the repository on the web server: `/srv/ppcshop-seal` → `/opt/ppcshop-seal` (installation, sync unit, nginx/Apache configuration, restart, troubleshooting). Existing installations: see section 9 of the new procedure.

## [0.3.1] – 2026-12-10

Reconciliation of documentation and repository state, text corrections only.

### Fixed
- Git tags `v0.2.0` and `v0.3.0` were missing on GitHub although the README promises a tag per version; as a result, the comparison links in this changelog led nowhere. The tags are to be added on the respective version commits (`642325c`, `37c9caf`), `v0.3.1` after merging into `main`.
- `docs/installation.md`: response of `/seal/` in stage 0 consistently given as **403** (previously partly "403 or 404"; nginx and Apache return 403 without `index.html` and without a directory listing, as described in `docs/fehlersuche.md`).
- `docs/installation.md`, overview of the files: `ppcshop-seal-le-ssl.conf` belongs only to variant B (certbot), not to C; `/etc/apache2/ports.conf` added for variant C with Apache.
- Alignment of comments and configuration lines that had shifted during the renaming in 0.3.0.

### Changed
- README, table "What is stored here": `docs/`, `VERSION`, `CHANGELOG.md`, `LICENSE` and `NOTICE` listed as well.

## [0.3.0] – 2026-12-10

Renaming "siegel" → "seal" in all technical names (before the first seal, stage 0).

### Changed
- Repository name in the documentation: `ppcshop-siegel` → `ppcshop-seal` (GitHub URLs, clone `/srv/ppcshop-seal`, systemd units `ppcshop-seal-abgleich.*`, nginx/Apache sites and log files).
- Folder `siegel/` → `seal/`, file names `siegel-NNNNNN.json/.tsr` → `seal-NNNNNN.json/.tsr`.
- Web path `https://www.ppcshop.online/siegel/` → `/seal/`, hostname `siegel-web` → `seal-web`.
- Admin user in the installation: `wolfgang` → `seal`.
- System user that owns the clone: `siegel` → `seal-sync` (a separate name so that it does not coincide with the admin user `seal`).

### Unchanged
- Names defined by PPCShop: `siegel-taeglich.sh`, `ppc-verify siegel`, unit `ppc-siegel`, `docs/betrieb-siegel.md` and the domain separation `"PPC-SIEGEL"` in the seal hash.
- German prose ("Siegel", "Tagessiegel").

## [0.2.0] – 2026-12-10

### Added
- `docs/installation.md`: installation of the seal web server from a fresh Debian 13 (base system, firewall, SSH, automatic updates, clone under `/srv/ppcshop-siegel` with a systemd timer for the sync) in three variants: nginx, Apache, sedat in front with nginx or Apache on 127.0.0.1 and PROXY Protocol v2. TLS via certbot or ACME DNS-01 in sedat.
- `docs/neustart.md`: reload/restart per service, order at boot, rebooting the machine, checks afterwards.
- `docs/fehlersuche.md`: troubleshooting layer by layer, with tables of typical messages and the logs.
- README: section "Setting up and running the web server".

## [0.1.1] – 2026-12-10

### Added
- `LICENSE`: Apache License 2.0.
- `NOTICE` with copyright and manufacturer details (Wolfgang Preier, Pilgersdorf).
- README: section "License and manufacturer".

## [0.1.0] – 2026-12-10

Stage 0: repository prepared, no seals yet.

### Added
- `README.md` with purpose, file structure, verification guide (`ppc-verify`, `openssl ts -verify`) and references to the procedure in PPCShop.
- Folder `siegel/` (empty, `.gitkeep`) and `schluessel/` with a description of the key format.
- `VERSION`, `CHANGELOG.md` and section "Versioning" in the README.
- `.gitattributes`: Git stores seals, timestamps and keys byte for byte (no line-ending conversion) so that hashes and signatures are correct on every system.

### Changed
- README: clarified that only `index.html` is rewritten on every run; seal, timestamp and key files are never changed.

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
