# ppcshop-seal

**Deutsch** · [English](en/README.md)

Öffentliche Siegel des Journals von **PPCShop** (Penguin Power Communication, Ing. Wolfgang Preier). Jeder kann hier ohne Zugang zum Shop prüfen, dass im Journal nachträglich nichts geändert, gelöscht oder eingefügt wurde (ShopPlan Kap. 06, Prüfung JOU-05).

## Was hier liegt

| Pfad | Inhalt | Wer schreibt |
|---|---|---|
| `seal/seal-NNNNNN.json` | Tagessiegel: Bereich der Journal-Folgenummern, letzter Hash der Kette, Merkle-Wurzel der Belege, Hash des Vorgänger-Siegels; signiert mit **Ed25519** und **ML-DSA-65** (FIPS 204, quantensicher) | täglicher Lauf `siegel-taeglich.sh` um 02:15 Wiener Zeit |
| `seal/seal-NNNNNN.tsr` | qualifizierter Zeitstempel nach RFC 3161 / eIDAS über das Siegel (sobald der Vertrauensdiensteanbieter feststeht) | derselbe Lauf |
| `index.html`, `index.<sprache>.html` | Liste aller Siegel, Deutsch in `index.html` (auch unter `https://www.ppcshop.online/seal/`), Englisch in `index.en.html`, weitere Sprachen ebenso | derselbe Lauf |
| `schluessel/<id>.oeffentlich.json` | öffentliche Schlüssel der Signier-VM | von Hand, bei jedem Schlüsselwechsel |
| `docs/` | Anleitungen für den Webserver (siehe unten) | von Hand |
| `en/` | englische Fassung aller Dokumente, gleiche Pfade | von Hand |
| `web/` | Erklärseite zu den Siegeln in 22 Sprachen (siehe „Sprachen“) | `web/bauen.py` |
| `VERSION`, `CHANGELOG.md` | Versionsnummer und Änderungen an Aufbau und Beschreibung (siehe „Versionierung“) | von Hand |
| `LICENSE`, `NOTICE` | Lizenz und Herstellerangaben | von Hand |

Der Lauf legt Siegel und Zeitstempel nur neu an und ändert oder löscht nie eine bestehende Datei; einzig `index.html` und `index.<sprache>.html` werden bei jedem Lauf neu geschrieben. Die Git-Historie ist damit eine zweite, öffentliche Kette: ein Siegel, das hier einmal stand, kann nicht unbemerkt verschwinden.

## Prüfen

Mit dem unabhängigen Prüfprogramm aus PPCShop (eigene Krypto-Umsetzung, RustCrypto):

```sh
ppc-verify siegel seal/ <journal-export.jsonl> schluessel/<id>.oeffentlich.json
```

Ohne Journal-Export lässt sich die Kette der Siegel selbst prüfen (Signaturen, Folge, Vorgänger-Hash). Den Journal-Export bekommen Prüfer (z. B. die Finanzbehörde) auf Anfrage.

Zeitstempel mit OpenSSL:

```sh
openssl ts -verify -in seal/seal-000001.tsr -token_in -digest <seal-hash hex> -CAfile <ca-des-anbieters.pem>
```

`<seal-hash>` ist SHA-256 über `"PPC-SIEGEL" 0x00 0x01` und den Siegelkörper in RFC-8785-Form; er steht im nächsten Siegel als `vorgaenger` und auf der Seite `index.html`.

## Webserver einrichten und betreiben

Anleitungen für den Server, der dieses Repository unter `https://www.ppcshop.online/seal/` ausliefert (ab frischem Debian 13 oder auf einem bestehenden Server). Installiert wird immer nach `/opt/ppcshop-seal` (allgemein `/opt/<name>`), Programme liegen immer in `/usr/local/bin`.

| Dokument | Inhalt |
|---|---|
| [`docs/installation.md`](docs/installation.md) | Grundsystem, dann wahlweise **nginx**, **Apache** oder **sedat** (vorn, mit nginx/Apache auf 127.0.0.1 dahinter); TLS, Abgleich mit GitHub alle 15 Minuten, Abnahme |
| [`docs/installation-bestehender-server.md`](docs/installation-bestehender-server.md) | Installation auf einem Server, auf dem schon etwas läuft: Bestandsaufnahme, Einbinden in vorhandenes nginx/Apache/sedat oder anderen Proxy, Firewall nur ergänzen, Umzug aus `/srv`, Abnahme, Rückbau |
| [`docs/installation-kmbhelp.md`](docs/installation-kmbhelp.md) | Ablauf für den bestehenden Server kmbhelp (nginx, ufw, certbot), Schritt für Schritt |
| [`docs/neustart.md`](docs/neustart.md) | Reload oder Restart, Reihenfolge der Dienste, Rechner neu starten, Prüfung danach |
| [`docs/fehlersuche.md`](docs/fehlersuche.md) | Schnellcheck, DNS, Firewall, Dienste, TLS, Abgleich, HTTP-Fehlercodes, sedat, Logs |

## Sprachen

Maßgeblich ist Deutsch. Alle Dokumente gibt es auch auf Englisch unter [`en/`](en/README.md).

Die öffentliche Erklärseite liegt unter `https://www.ppcshop.online/seal/web/` (Quelle: [`web/`](web/index.html)) in 22 Sprachen: Deutsch, Englisch, Dänisch, Estnisch, Finnisch, Französisch, Galicisch, Italienisch, Katalanisch, Kroatisch, Lettisch, Litauisch, Niederländisch, Polnisch, Portugiesisch, Rumänisch, Schwedisch, Slowakisch, Slowenisch, Spanisch, Tschechisch und Ungarisch. Auswahl: Amtssprachen der EU mit mehr als 1 Million Muttersprachlern ohne Griechisch und Bulgarisch, dazu Katalanisch und Galicisch. Die Übersetzungen sind maschinell erstellt und noch nicht von Muttersprachlern geprüft; das steht auch auf den Seiten.

Die Liste der Siegel selbst erzeugt PPCShop (ab 0.8.29) auf Deutsch (`index.html`), Englisch (`index.en.html`) und in den übrigen Sprachen der Erklärseite (`index.<sprache>.html`). Jede Erklärseite verlinkt die Liste in ihrer Sprache.

```sh
python3 web/bauen.py             # Seiten nach einer Textänderung neu bauen
python3 web/bauen.py --pruefen   # Texte, Seiten, Sprachpaare und Links prüfen
```

Texte ändern: `web/texte/<code>.json`, dann neu bauen. Neue Sprache: eine Textdatei `web/texte/<code>.json` mit denselben Schlüsseln wie `de.json` anlegen, dann neu bauen; Umschalter und Sprachauswahl kommen von selbst dazu. Wer ein deutsches Dokument ändert, zieht die Fassung unter `en/` mit.

## Versionierung

Die Versionsnummer in `VERSION` beschreibt **Aufbau, Dateiformate und Beschreibung dieses Repositorys**, nicht die einzelnen Siegel. Sie folgt [Semantic Versioning](https://semver.org/lang/de/):

- **MAJOR**: Änderung, mit der alte Prüfprogramme neue Siegel nicht mehr prüfen können (z. B. neue Formatversion im Siegelkörper, anderes Signaturverfahren).
- **MINOR**: neue Dateien oder Angaben, die bestehende Prüfungen nicht stören (z. B. erstmals Zeitstempel `.tsr`, neuer Schlüssel nach Wechsel).
- **PATCH**: nur Beschreibung, Korrekturen an Texten, Übersetzungen und Erklärseiten.

Jede Version bekommt einen Git-Tag `vX.Y.Z` und einen Eintrag in [`CHANGELOG.md`](CHANGELOG.md). Die täglichen Siegel-Commits ändern die Version nicht.

## Verfahren

Format, Schlüssel und Ablauf: PPCShop `docs/betrieb-siegel.md` und `docs/schnittstellen/`; Plan: ShopPlan Kap. 06.

Solange der Shop nicht in Betrieb ist (Stufe 0), enthält dieses Repository noch keine Siegel, nur diese Beschreibung und die Betriebsanleitungen unter `docs/`.

## Lizenz und Hersteller

Lizenziert unter der [Apache License 2.0](LICENSE); Herstellerangaben in [`NOTICE`](NOTICE).

Hersteller: Wolfgang Preier, Penguin Power Communication, Sportplatzgasse 3, 7441 Pilgersdorf, Österreich · <https://www.ppc.at> · preier@ppc.at · +43 664 8585826
