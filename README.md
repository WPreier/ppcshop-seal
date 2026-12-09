# ppcshop-siegel

Öffentliche Siegel des Journals von **PPCShop** (Penguin Power Communication, Ing. Wolfgang Preier). Jeder kann hier ohne Zugang zum Shop prüfen, dass im Journal nachträglich nichts geändert, gelöscht oder eingefügt wurde (ShopPlan Kap. 06, Prüfung JOU-05).

## Was hier liegt

| Pfad | Inhalt | Wer schreibt |
|---|---|---|
| `siegel/siegel-NNNNNN.json` | Tagessiegel: Bereich der Journal-Folgenummern, letzter Hash der Kette, Merkle-Wurzel der Belege, Hash des Vorgänger-Siegels; signiert mit **Ed25519** und **ML-DSA-65** (FIPS 204, quantensicher) | täglicher Lauf `siegel-taeglich.sh` um 02:15 Wiener Zeit |
| `siegel/siegel-NNNNNN.tsr` | qualifizierter Zeitstempel nach RFC 3161 / eIDAS über das Siegel (sobald der Vertrauensdiensteanbieter feststeht) | derselbe Lauf |
| `index.html` | Liste aller Siegel (auch unter `https://www.ppcshop.online/siegel/`) | derselbe Lauf |
| `schluessel/<id>.oeffentlich.json` | öffentliche Schlüssel der Signier-VM | von Hand, bei jedem Schlüsselwechsel |

Der Lauf schreibt nur neue Dateien und ändert nie eine bestehende. Die Git-Historie ist damit eine zweite, öffentliche Kette: ein Siegel, das hier einmal stand, kann nicht unbemerkt verschwinden.

## Prüfen

Mit dem unabhängigen Prüfprogramm aus PPCShop (eigene Krypto-Umsetzung, RustCrypto):

```sh
ppc-verify siegel siegel/ <journal-export.jsonl> schluessel/<id>.oeffentlich.json
```

Ohne Journal-Export lässt sich die Kette der Siegel selbst prüfen (Signaturen, Folge, Vorgänger-Hash). Den Journal-Export bekommen Prüfer (z. B. die Finanzbehörde) auf Anfrage.

Zeitstempel mit OpenSSL:

```sh
openssl ts -verify -in siegel/siegel-000001.tsr -token_in -digest <siegel-hash hex> -CAfile <ca-des-anbieters.pem>
```

`<siegel-hash>` ist SHA-256 über `"PPC-SIEGEL" 0x00 0x01` und den Siegelkörper in RFC-8785-Form; er steht im nächsten Siegel als `vorgaenger` und auf der Seite `index.html`.

## Verfahren

Format, Schlüssel und Ablauf: PPCShop `docs/betrieb-siegel.md` und `docs/schnittstellen/`; Plan: ShopPlan Kap. 06.

Solange der Shop nicht in Betrieb ist (Stufe 0), ist dieses Repository leer bis auf diese Beschreibung.
