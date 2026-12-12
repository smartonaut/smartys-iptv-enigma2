#!/usr/bin/env python3
"""Prueft und baut die Uebersetzungen des Smartys-IPTV-Plugins.

    python3 tools/i18n.py pruefen     jede Sprache gegen die Texte im Code (fehlend, Platzhalter)
    python3 tools/i18n.py bauen       jede .po-Datei unter plugin/locale in eine .mo-Datei uebersetzen

Die Texte stehen im Code deutsch und werden mit _("...") uebersetzt. Fehlt ein
Text in einer Sprache, zeigt das Plugin dafuer die englische Fassung; fehlt er
auch dort, steht der deutsche Text. `pruefen` meldet beides, damit nichts
unbemerkt bleibt.
"""
import glob
import ast
import os
import re
import subprocess
import sys

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(HIER, "plugin")
KODIERUNG = "utf-8"
PLATZHALTER = re.compile(r"%(?:\.\d+)?[sdf]|%\d*\.?\d*[sdf]")


def texte_im_code():
    funde = set()
    for datei in sorted(glob.glob(os.path.join(PLUGIN, "*.py"))):
        with open(datei, encoding=KODIERUNG) as f:
            baum = ast.parse(f.read())
        for knoten in ast.walk(baum):
            if (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name) and knoten.func.id == "_"
                    and knoten.args and isinstance(knoten.args[0], ast.Constant) and isinstance(knoten.args[0].value, str)
                    and knoten.args[0].value.strip()):
                funde.add(knoten.args[0].value)
    return funde


def po_lesen(pfad):
    """Liest msgid/msgstr-Paare einer .po-Datei (mehrzeilige Zeichenketten und Fluchtzeichen inklusive)."""
    eintraege = {}
    schluessel = None
    with open(pfad, encoding=KODIERUNG) as f:
        for zeile in f:
            zeile = zeile.strip()
            if zeile.startswith("msgid "):
                schluessel = _zeichenkette(zeile[6:])
            elif zeile.startswith("msgstr ") and schluessel is not None:
                eintraege[schluessel] = _zeichenkette(zeile[7:])
                schluessel = None
            elif zeile.startswith('"') and schluessel is not None:
                raise SystemExit("mehrzeilige Zeichenkette in %s — bitte einzeilig schreiben" % pfad)
    return eintraege


def _zeichenkette(text):
    text = text.strip()
    if not (text.startswith('"') and text.endswith('"')):
        raise SystemExit("keine Zeichenkette: %r" % text)
    return text[1:-1].encode(KODIERUNG).decode("unicode_escape").encode("latin-1").decode(KODIERUNG)


def po_schreiben(pfad, eintraege, kopf):
    with open(pfad, "w", encoding=KODIERUNG) as f:
        f.write(kopf)
        for schluessel in sorted(eintraege):
            f.write("\nmsgid %s\nmsgstr %s\n" % (_po_zeichenkette(schluessel), _po_zeichenkette(eintraege[schluessel])))


def _po_zeichenkette(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def pruefen():
    code = texte_im_code()
    fehler = 0
    hinweise = 0
    po_dateien = sorted(glob.glob(os.path.join(PLUGIN, "locale", "*", "LC_MESSAGES", "SmartysIPTV.po")))
    if not po_dateien:
        print("keine .po-Dateien unter plugin/locale gefunden")
        return 1
    print("Texte im Code: %d" % len(code))
    for pfad in po_dateien:
        sprache = pfad.split(os.sep)[-3]
        eintraege = po_lesen(pfad)
        fehlend = sorted(code - set(eintraege))
        falsch = sorted(t for t in code & set(eintraege) if sorted(PLATZHALTER.findall(t)) != sorted(PLATZHALTER.findall(eintraege[t])))
        leer = sorted(t for t in code & set(eintraege) if not eintraege[t].strip())
        stand = "%.0f %% uebersetzt" % (100.0 * (len(code) - len(fehlend)) / max(1, len(code)))
        print("%-6s %s | fehlt: %d | Platzhalter abweichend: %d | leer: %d" % (sprache, stand, len(fehlend), len(falsch), len(leer)))
        for t in fehlend[:8]:
            print("   fehlt: %r" % t[:80])
        for t in falsch[:8]:
            print("   Platzhalter: %r -> %r" % (t[:60], eintraege[t][:60]))
        # In der englischen Fassung (Rueckfall fuer alle Sprachen) ist Fehlen ein Fehler;
        # in den anderen zeigt das Plugin dafuer Englisch, das bleibt eine Meldung.
        fehler += len(falsch) + len(leer) + (len(fehlend) if sprache == "en" else 0)
        hinweise += len(fehlend) if sprache != "en" else 0
    englisch = os.path.join(PLUGIN, "locale", "en", "LC_MESSAGES", "SmartysIPTV.po")
    if not os.path.exists(englisch):
        print("die englische Fassung fehlt - sie ist die Rueckfalloption fuer alle anderen Sprachen")
        fehler += 1
    print("Ergebnis: %d Fehler | %d Texte in anderen Sprachen ohne Uebersetzung (Englisch erscheint)" % (fehler, hinweise))
    return 1 if fehler else 0


def bauen():
    ok = 0
    for po in sorted(glob.glob(os.path.join(PLUGIN, "locale", "*", "LC_MESSAGES", "SmartysIPTV.po"))):
        mo = po[:-3] + ".mo"
        r = subprocess.run(["msgfmt", "--check", "-o", mo, po], capture_output=True, text=True)
        if r.returncode:
            print("FEHLER in %s: %s" % (po, r.stderr.strip()[:200]))
            ok += 1
        else:
            print("uebersetzt: %s" % os.path.relpath(mo, HIER))
    return 1 if ok else 0


if __name__ == "__main__":
    auftrag = sys.argv[1] if len(sys.argv) > 1 else "pruefen"
    sys.exit(pruefen() if auftrag == "pruefen" else bauen() if auftrag == "bauen" else 2)
