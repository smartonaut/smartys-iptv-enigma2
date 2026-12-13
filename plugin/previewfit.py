# -*- coding: utf-8 -*-
"""Vorschau-Fenster ausrichten: das Plugin misst selbst, in welchem Massstab
die Box das Menue wirklich anzeigt, und setzt das Video-Fenster dorthin, wo
sein Rahmen steht (Wunsch von Smarty: der Player passt sich der Aufloesung
des Receivers automatisch an).

Warum das noetig ist: Enigma2 uebergibt dem Treiber das Video-Fenster in
einem festen 720x576-Raum (Breite * 720 / Menuebreite, Hoehe * 576 /
Menuehoehe); der Treiber rechnet das auf die Video-Ausgabe um. Auf manchen
Geraeten zeigt die Firmware das Menue aber mit einem anderen Massstab, als sie
das Video-Fenster setzt — gemessen am 13.12.2026 auf einem SF8008 (Hisilicon,
openATV 7.5.1, Menue 1280x720, Ausgabe 1080p): Menue etwa beim 1,2-fachen, das
Video beim 1,5-fachen, die Vorschau stand rechts neben ihrem Rahmen.

Wie es funktioniert: Das Bild der Box wird ueber ihre eigene Web-Schnittstelle
auf der Box selbst geholt (localhost, /grab?format=bmp) und die Kartenflaeche
der Senderliste darin vermessen. Breite und Hoehe der Flaeche ergeben den
Massstab, ihre Lage den Versatz. Daraus folgt das Ziel-Rechteck des
Vorschaufensters in Bildpixeln; als 720x576-Werte nach /proc/stb/vmpeg/0/dst_*
geschrieben, legt der Treiber das Video genau dorthin. Nichts messbar
(Schnittstelle mit Passwort, Bild ohne Karte, unplaubile Werte): es bleibt
alles, wie es war.

Alles laeuft in einem Hintergrund-Thread; ein Fehler darf nie ins Menue wirken.
"""

import struct
import threading
import time

from . import diag
from . import theme

RAUM = (720, 576)  # Zielraum, in dem Enigma2 dem Treiber das Fenster nennt
ZIEL = "/proc/stb/vmpeg/0/dst_%s"
ADRESSE = "http://127.0.0.1/grab?format=bmp"

_generation = 0


def rechteck():
    """(x, y, Breite, Hoehe) des Vorschaufensters in Referenz-Einheiten."""
    x, dy, b, h = theme.VORSCHAU
    return (x, theme.KARTE_Y + dy, b, h)


def karte():
    """(x, y, Breite, Hoehe) der Kartenflaeche der Senderliste in
    Referenz-Einheiten — der links und oben freie Rand der Karte ist die
    Messstrecke."""
    list_x, _list_w, karte_w, karte_y = theme.liste_geometrie(True)
    return (list_x - 11, karte_y + 1, karte_w - 2, theme.LIST_H + 22)


def farbe_bgr(hexfarbe):
    """'#rrggbb' -> (b, g, r), die Reihenfolge der Bytes in einer BMP-Datei."""
    w = hexfarbe.lstrip("#")
    return (int(w[4:6], 16), int(w[2:4], 16), int(w[0:2], 16))


def bmp_daten(roh):
    """(Breite, Hoehe, Zeilenlaenge, Bildoffset, Bytes je Pixel, von unten) einer
    BMP-Datei oder None, wenn es keine lesbare 24/32-Bit-BMP ist."""
    if len(roh) < 54 or roh[:2] != b"BM":
        return None
    offset = struct.unpack_from("<I", roh, 10)[0]
    w, h = struct.unpack_from("<ii", roh, 18)
    bpp = struct.unpack_from("<H", roh, 28)[0]
    compression = struct.unpack_from("<I", roh, 30)[0]
    if bpp not in (24, 32) or compression != 0 or w <= 0 or h == 0:
        return None
    return (w, abs(h), ((w * bpp + 31) // 32) * 4, offset, bpp // 8, h > 0)


def _ist_karte(z, i):
    """Pixel an der Byte-Position i einer BMP-Zeile gehoert zur Kartenflaeche.

    Die Box gibt die Farben des Menues leicht verschoben wieder (gemessen auf
    dem SF8008: #141a2a erscheint als #15192a, der schwarze Hintergrund als
    reines Schwarz). Deshalb kein Vergleich mit einer festen Farbe, sondern
    ein Kriterium: dunkles Blau, deutlich blaustichig, nicht der Hintergrund
    (fast schwarz) und nicht Rahmen oder Auswahl (heller)."""
    b = z[i]
    g = z[i + 1]
    r = z[i + 2]
    s = r + g + b
    return 30 <= s <= 150 and b - r >= 12


def _laeufe(werte, luecke=3):
    """Alle ununterbrochenen Laeufe von True in den Werten als (Anfang, Laenge);
    bis `luecke` Pixel ohne True im Lauf werden ueberbrueckt."""
    laeufe = []
    start = None
    letzter = -100
    n = 0
    for x, ok in werte:
        if ok:
            if start is None:
                start = x
                n = 1
            elif x - letzter <= luecke:
                n += 1
            else:
                laeufe.append((start, n))
                start = x
                n = 1
            letzter = x
    if start is not None:
        laeufe.append((start, n))
    return laeufe


def _laengster_lauf_start(werte, luecke=3):
    """(Laenge, Anfang) des laengsten Laufs."""
    laenge, anfang = max(((n, s) for s, n in _laeufe(werte, luecke)), default=(0, 0))
    return laenge, anfang


def messe(roh, hexfarbe=None):
    """Vermisst die Kartenflaeche der Senderliste im Bild. Liefert
    (x, y, Breite, Hoehe) in Bildpixeln oder None. hexfarbe wird nicht mehr
    benoetigt (die Box verschiebt die Farben).

    Drei Schritte:
    1. Linker Rand der Karte: Anfang des laengsten Kartenlaufs quer (er reicht
       in Zeilen neben der Programm-Karte weiter als die Karte — der Anfang
       bleibt trotzdem richtig).
    2. Oberer Rand: Anfang des laengsten Kartenlaufs senkrecht im freien
       linken Rand der Karte.
    3. Breite: der Kartenlauf in den freien Zeilen zwischen oberem Rand und
       Listenbeginn — dort gibt es neben der Karte nur den schwarzen Zwischen-
       raum zum Vorschaufenster, er endet deshalb an der Kante der Karte.
    Die Hoehe ist nur eine Gegenprobe (sie kann unterbrochen sein)."""
    d = bmp_daten(roh)
    if not d:
        return None
    w, h, zeile, offset, ppb, von_unten = d

    def zeile_von(y):
        ry = (h - 1 - y) if von_unten else y
        a = offset + ry * zeile
        return roh[a:a + w * ppb]

    # 1. Linker Rand
    anfaenge = []
    laengste = 0
    for y in range(int(h * 0.08), min(h, int(h * 0.6)), 6):
        z = zeile_von(y)
        n, s = _laengster_lauf_start(
            ((x, _ist_karte(z, x * ppb)) for x in range(w)))
        if n >= 0.35 * w:
            anfaenge.append(s)
        laengste = max(laengste, n)
    if len(anfaenge) < 3 or laengste < 40:
        return None
    anfaenge.sort()
    x0 = anfaenge[len(anfaenge) // 2]  # der haeufigste Rand, keine Ausreisser

    # 2. Oberer Rand im freien linken Rand der Karte: der frueheste Beginn
    #    eines langen Laufs (die Flaeche kann unterbrochen sein; der laengste
    #    Lauf begoenne sonst zu tief).
    k_roh = max(laengste / float(karte()[2]), 0.5)
    mindestens = 0.25 * karte()[3] * k_roh
    hoehe = 0
    y0 = None
    for x in range(x0 + 1, x0 + max(3, int(0.012 * laengste))):
        spalte = []
        for y in range(h):
            ry = (h - 1 - y) if von_unten else y
            a = offset + ry * zeile + x * ppb
            spalte.append((y, _ist_karte(roh, a)))
        for s, n in _laeufe(spalte):
            if n >= mindestens:
                hoehe = max(hoehe, n)
                y0 = s if y0 is None else min(y0, s)
    if hoehe < 40 or y0 is None:
        return None

    # 3. Breite in den freien Zeilen oberhalb der Liste (11 Referenz-Pixel,
    #    abzueglich Sicherheit); grober Massstab aus der Gegenprobe-Hoehe
    k_roh = max(hoehe / float(karte()[3]), 0.5)
    breite = 0
    for y in range(y0 + 2, y0 + max(4, int(8 * k_roh)), 2):
        z = zeile_von(y)
        n = 0
        x = x0
        luecke = 0
        while x < w:
            if _ist_karte(z, x * ppb):
                n += 1
                luecke = 0
            else:
                luecke += 1
                if luecke > 3:
                    break
                n += 1
            x += 1
        breite = max(breite, n - min(luecke, 3))
    if breite < 40:
        return None
    return (x0, y0, breite, hoehe)


def massstab(karte_px):
    """(Massstab, Massstab, Versatz x, Versatz y): so wird das Menue der
    Referenzgroesse auf dem Bild gezeigt.

    Der Massstab kommt aus der Kartenbreite im freien Streifen oberhalb der
    Liste: Dort ist die Flaeche immer unversehrt. Die Hoehe dient nur als
    Gegenprobe und liefert den oberen Rand; sie kann unterbrochen sein
    (zu kurz) oder an einen dunklen Bereich anschliessen (zu lang). Menues
    werden gleichmaessig skaliert, deshalb gilt ein Wert fuer beide Richtungen."""
    rx, ry, rw, rh = karte()
    k = karte_px[2] / float(rw)
    return (k, k, karte_px[0] - rx * k, karte_px[1] - ry * k)


def ziel_fenster(karte_px):
    """(x, y, Breite, Hoehe) des Vorschaufensters in Bildpixeln."""
    k_x, k_y, dx, dy = massstab(karte_px)
    x, y, b, h = rechteck()
    return (int(round(dx + x * k_x)), int(round(dy + y * k_y)),
            int(round(b * k_x)), int(round(h * k_y)))


def fenster_zu_dst(z, w, h):
    """Bildpixel -> Werte im 720x576-Raum, den der Treiber erwartet."""
    links, oben, b, hh = z
    return (links * RAUM[0] // w, oben * RAUM[1] // h,
            max(1, b * RAUM[0] // w), max(1, hh * RAUM[1] // h))


def plausibel(karte_px, w, h):
    """Nur mit vernuenftigen Messwerten wird das Fenster veraendert."""
    if not karte_px:
        return False
    k_x, k_y, dx, dy = massstab(karte_px)
    if not (0.45 <= k_x <= (w + 8) / float(theme.REF_W)):
        return False
    if not (0.45 <= k_y <= (h + 8) / float(theme.REF_H)):
        return False
    # Gegenprobe Hoehe: die Kartenhoehe kann an einer Stelle unterbrochen
    # sein (dann ist sie kuerzer), darf aber nicht deutlich kleiner oder
    # groesser sein als die Breite es erwarten laesst — sonst ist es nicht
    # die Kartenflaeche der Liste.
    if not (0.5 * karte()[3] * k_x <= karte_px[3] <= 1.15 * karte()[3] * k_x + 4):
        return False
    if not (-0.15 * w <= dx <= 0.25 * w and -0.15 * h <= dy <= 0.25 * h):
        return False
    return True


def soll_schreiben(alt, neu):
    """False, wenn Enigma2 das Fenster schon so gesetzt hat (Abweichung
    hoechstens ein Pixel) — dann bleibt alles, wie es ist."""
    if alt is None:
        return True
    return max(abs(a - b) for a, b in zip(alt, neu)) > 1


def lies_dst():
    """(links, oben, Breite, Hoehe) im 720x576-Raum, wie es zuletzt gesetzt war."""
    try:
        werte = []
        for name in ("left", "top", "width", "height"):
            with open(ZIEL % name) as f:
                werte.append(int(f.read().strip() or "0", 16))
        return tuple(werte)
    except Exception:
        return None


def schreibe_dst(links, oben, breite, hoehe):
    """Setzt das Video-Fenster des Haupt-Decoders (Format wie Enigma2)."""
    for name, wert in (("left", links), ("top", oben), ("width", breite),
                       ("height", hoehe), ("apply", 1)):
        with open(ZIEL % name, "w") as f:
            f.write("%08x\n" % int(wert))


def hole_bild(timeout=4):
    """Aktuelles Bild der Box (BMP) ueber ihre eigene Schnittstelle, oder None."""
    try:
        try:
            from urllib.request import urlopen
        except ImportError:  # Python 2
            from urllib2 import urlopen
        with urlopen(ADRESSE, timeout=timeout) as r:
            roh = r.read()
    except Exception as e:
        diag.log("Vorschau-Ausrichtung: kein Bild der Box (%r)" % (e,))
        return None
    return roh if roh[:2] == b"BM" else None


def starte(bildschirm, verzogerung=900):
    """Misst (einmal je Bildschirm) und richtet das Vorschaufenster nach der
    Verzoegerung aus — im Hintergrund. stoppe() bricht eine laufende Ausrichtung
    ab (der Bildschirm wurde geschlossen, das Video ist wieder im Vollbild)."""
    global _generation
    _generation += 1
    meine = _generation

    def _arbeit():
        if verzogerung:
            time.sleep(verzogerung / 1000.0)
        if meine != _generation:
            return
        try:
            messung = getattr(bildschirm, "_previewfit", None)
            if messung is None:
                roh = hole_bild()
                if not roh:
                    return
                d = bmp_daten(roh)
                karte_px = messe(roh) if d else None
                if not d or not plausibel(karte_px, d[0], d[1]):
                    diag.log("Vorschau-Ausrichtung: Menüfläche nicht messbar (%s) — Vorschau bleibt, wie die Box sie setzt"
                             % (karte_px,))
                    return
                messung = (karte_px, d[0], d[1])
                bildschirm._previewfit = messung
            karte_px, w, h = messung
            k_x, k_y, dx, dy = massstab(karte_px)
            z = ziel_fenster(karte_px)
            neu = fenster_zu_dst(z, w, h)
            if not soll_schreiben(lies_dst(), neu):
                return
            schreibe_dst(*neu)
            diag.log("Vorschau-Ausrichtung: Menü %dx%d · Bild %dx%d · Maßstab %.3f/%.3f · Versatz %.0f/%.0f → Fenster %d %d %d %d"
                     % (theme.osd_size()[0], theme.osd_size()[1], w, h, k_x, k_y, dx, dy,
                        z[0], z[1], z[2], z[3]))
        except Exception as e:
            diag.log("Vorschau-Ausrichtung: %r" % (e,))

    threading.Thread(target=_arbeit, daemon=True).start()


def stoppe():
    """Bildschirm zu: eine noch wartende Ausrichtung darf nicht mehr
    schreiben (sonst würde das Vollbildvideo auf den Rahmen verkleinert)."""
    global _generation
    _generation += 1
