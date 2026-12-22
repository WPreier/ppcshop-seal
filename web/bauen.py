#!/usr/bin/env python3
"""Baut die mehrsprachigen Webseiten aus web/texte/*.json nach web/<sprache>/index.html.

    python3 web/bauen.py             Seiten neu schreiben
    python3 web/bauen.py --pruefen   nur prüfen (Texte, erzeugte Seiten, Sprachpaare, Links)

Nur Standardbibliothek. Neue Sprache: web/texte/<code>.json anlegen und neu bauen.
Berührt nie seal/, schluessel/ oder die index.html im Hauptordner (die schreibt der Siegellauf).
"""
import json
import re
import sys
from html import escape
from pathlib import Path

WEB = Path(__file__).resolve().parent
WURZEL = WEB.parent
GITHUB = "https://github.com/WPreier/ppcshop-seal"
OEFFENTLICH = "https://www.ppcshop.online/seal/web/"
VORRANG = ["de", "en"]  # stehen in der Sprachauswahl vorn, danach alphabetisch nach Code

# Deutsche Dokumente mit englischer Fassung unter en/<gleicher Pfad>
DOKUMENTE = ["README.md", "CHANGELOG.md", "schluessel/README.md"] + sorted(
    p.relative_to(WURZEL).as_posix() for p in (WURZEL / "docs").glob("*.md")
)

STIL = """
:root { color-scheme: light dark; }
body { font-family: system-ui, sans-serif; margin: 0 auto; max-width: 60rem; padding: 1rem; line-height: 1.5; color: #1a1a1a; background: #fff; }
a { color: #0b57a4; }
nav ul { display: flex; flex-wrap: wrap; gap: .25rem 1rem; list-style: none; padding: 0; }
nav a { display: inline-block; padding: .25rem 0; }
[aria-current] { font-weight: 700; }
table { border-collapse: collapse; }
th, td { border-bottom: 1px solid #ccc; padding: .4rem 1rem .4rem 0; text-align: left; vertical-align: top; }
pre { overflow-x: auto; background: #f2f2f2; padding: .75rem; }
.hinweis { border-left: .25rem solid #0b57a4; padding-left: .75rem; }
.sprung { position: absolute; left: -100vw; }
.sprung:focus { position: static; }
footer { border-top: 1px solid #ccc; margin-top: 2rem; }
@media (prefers-color-scheme: dark) {
  body { color: #eee; background: #161616; }
  a { color: #8ec5ff; }
  pre { background: #262626; }
  .hinweis { border-color: #8ec5ff; }
}
"""


def texte_laden():
    texte = {p.stem: json.loads(p.read_text("utf-8")) for p in (WEB / "texte").glob("*.json")}
    folge = VORRANG + sorted(set(texte) - set(VORRANG))
    return {code: texte[code] for code in folge}


def kopf(code, titel, alle):
    verweise = "".join(
        f'<link rel="alternate" hreflang="{c}" href="{OEFFENTLICH}{c}/">\n' for c in alle
    )
    return f"""<!DOCTYPE html>
<html lang="{code}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(titel)} – PPCShop</title>
{verweise}<link rel="alternate" hreflang="x-default" href="{OEFFENTLICH}">
<style>{STIL}</style>
</head>
<body>
"""


def sprachliste(alle, aktuell, pfad):
    aktiv = ' aria-current="page"'
    punkte = "".join(
        f'<li><a href="{pfad}{c}/" lang="{c}" hreflang="{c}"'
        f'{aktiv if c == aktuell else ""}>{escape(t["name"])}</a></li>\n'
        for c, t in alle.items()
    )
    return f"<ul>\n{punkte}</ul>"


def seite(code, alle):
    t = {k: escape(v) if isinstance(v, str) else v for k, v in alle[code].items()}
    if code == "de":
        zeilen = ""
    else:
        zeilen = "".join(
            f'<tr><th scope="row" lang="de">{escape(d)}</th><td>{escape(u)}</td></tr>\n'
            for d, u in zip(alle["de"]["spalten"], t["spalten"])
        )
        zeilen = (
            f"<h2>{t['spalten_titel']}</h2>\n<table>\n<thead><tr>"
            f'<th scope="col">{t["spalten_liste"]}</th><th scope="col">{t["spalten_bedeutung"]}</th>'
            f"</tr></thead>\n<tbody>\n{zeilen}</tbody>\n</table>\n"
        )
    doku = f"{GITHUB}/blob/main/{'README.md' if code == 'de' else 'en/README.md'}"
    hinweis = f'<p class="hinweis">{t["hinweis"]}</p>\n' if t["hinweis"] else ""
    return (
        kopf(code, alle[code]["titel"], alle)
        + f"""<a class="sprung" href="#inhalt">{t['sprung']}</a>
<header>
<nav aria-label="{t['sprachen']}">
{sprachliste(alle, code, '../')}
</nav>
</header>
<main id="inhalt">
<h1>{t['titel']}</h1>
{hinweis}<p>{t['absatz_inhalt']}</p>
<p>{t['absatz_signatur']}</p>
<p>{t['absatz_zeitstempel']}</p>
<h2>{t['liste_titel']}</h2>
<p>{t['liste_text']}</p>
<p><a href="../../index.html" hreflang="de">{t['liste_link']}</a></p>
{zeilen}<h2>{t['pruefen_titel']}</h2>
<p>{t['pruefen_text']}</p>
<pre tabindex="0"><code>ppc-verify siegel seal/ journal.jsonl schluessel/&lt;id&gt;.oeffentlich.json</code></pre>
<ul>
<li><a href="{GITHUB}/tree/main/schluessel">{t['schluessel']}</a></li>
<li><a href="{doku}">{t['dokumentation']}</a></li>
<li><a href="{GITHUB}">{t['quelltext']}</a></li>
</ul>
</main>
<footer>
<p>{t['hersteller']}: Wolfgang Preier, Penguin Power Communication, Sportplatzgasse 3, 7441 Pilgersdorf, <span lang="de">Österreich</span> · <a href="https://www.ppc.at">www.ppc.at</a></p>
</footer>
</body>
</html>
"""
    )


def auswahl(alle):
    titel = f'{alle["de"]["sprachen"]} / {alle["en"]["sprachen"]}'
    return (
        kopf("en", "Language", alle)
        + f"""<main id="inhalt">
<h1><span lang="de">{escape(alle['de']['sprachen'])}</span> / {escape(alle['en']['sprachen'])}</h1>
<nav aria-label="{escape(titel)}">
{sprachliste(alle, None, '')}
</nav>
</main>
</body>
</html>
"""
    )


def seiten_erzeugen(alle):
    ziel = {WEB / "index.html": auswahl(alle)}
    ziel.update({WEB / c / "index.html": seite(c, alle) for c in alle})
    return ziel


def anker(text):
    """Sprungziele, wie GitHub sie aus Überschriften bildet."""
    gefunden, zahl = set(), {}
    for h in re.findall(r"^#{1,6} (.*)$", ohne_code(text), re.M):
        h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).lower()
        a = re.sub(r"[^\w\- ]", "", h).replace(" ", "-")
        n = zahl.get(a, 0)
        zahl[a] = n + 1
        gefunden.add(f"{a}-{n}" if n else a)
    return gefunden


def ohne_code(text):
    return re.sub(r"^\s*```.*?^\s*```\s*$", "", text, flags=re.M | re.S)


def gliederung(text):
    """Überschriftenebenen und Zahl der Codeblöcke: muss in beiden Sprachen gleich sein."""
    return re.findall(r"^#+(?= )", ohne_code(text), re.M), len(re.findall(r"^\s*```", text, re.M))


def pruefen(alle, ziel):
    fehler = []
    muster = alle["de"]
    for c, t in alle.items():
        if set(t) != set(muster):
            fehler.append(f"texte/{c}.json: Schlüssel weichen ab: {sorted(set(t) ^ set(muster))}")
        elif len(t["spalten"]) != len(muster["spalten"]):
            fehler.append(f"texte/{c}.json: Zahl der Spalten weicht ab")
        fehler += [f"texte/{c}.json: {k} ist leer" for k, v in t.items() if not v and k != "hinweis"]
        if c != "de" and not t.get("hinweis"):
            fehler.append(f"texte/{c}.json: hinweis fehlt")
    for p, inhalt in ziel.items():
        if not p.exists() or p.read_text("utf-8") != inhalt:
            fehler.append(f"{p.relative_to(WURZEL)}: nicht aktuell, web/bauen.py ausführen")
    ordner = {p.parent.name for p in WEB.glob("*/index.html")}
    fehler += [f"web/{o}: Sprache ohne Textdatei" for o in sorted(ordner - set(alle))]

    for d in DOKUMENTE:
        de, en = WURZEL / d, WURZEL / "en" / d
        if not en.exists():
            fehler.append(f"en/{d}: englische Fassung fehlt")
        elif gliederung(de.read_text("utf-8")) != gliederung(en.read_text("utf-8")):
            fehler.append(f"{d}: Gliederung in Deutsch und Englisch verschieden")
    for p in [WURZEL / d for d in DOKUMENTE] + list((WURZEL / "en").rglob("*.md")):
        text = re.sub(r"`[^`\n]*`", "", ohne_code(p.read_text("utf-8")))
        for link in re.findall(r"\]\(([^)\s]+)\)", text):
            if "://" in link or link.startswith("mailto:"):
                continue
            pfad, _, sprung = link.partition("#")
            datei = (p.parent / pfad).resolve() if pfad else p
            if not datei.exists():
                fehler.append(f"{p.relative_to(WURZEL)}: Link ins Leere: {link}")
            elif sprung and sprung not in anker(datei.read_text("utf-8")):
                fehler.append(f"{p.relative_to(WURZEL)}: Sprungziel fehlt: {link}")
    return fehler


def main():
    alle = texte_laden()
    ziel = seiten_erzeugen(alle)
    if sys.argv[1:] == ["--pruefen"]:
        fehler = pruefen(alle, ziel)
        print("\n".join(fehler) or f"{len(alle)} Sprachen, {len(DOKUMENTE)} Dokumentpaare: in Ordnung")
        return 1 if fehler else 0
    if sys.argv[1:]:
        print(__doc__)
        return 2
    for p, inhalt in ziel.items():
        p.parent.mkdir(exist_ok=True)
        p.write_text(inhalt, "utf-8", newline="\n")
    print(f"{len(ziel)} Seiten geschrieben")
    return 0


if __name__ == "__main__":
    sys.exit(main())
