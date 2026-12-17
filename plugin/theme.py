# -*- coding: utf-8 -*-
"""Smartys IPTV — Farben, Auflösungs-Erkennung und Skin-Builder.

Die Box unterstützt mehrere OSD-Auflösungen (720p / 1080p / 4K). Statt
fester Pixelwerte skalieren wir alle Layouts proportional zur aktuellen
Skin-Auflösung (Referenz: 1280x720).

Farbschema identisch zum Web-Panel (panel.smartys.tech).

Aufbau eines Screens (von oben nach unten):
  Goldkante am linken Rand | Logo + Titel + Untertitel | Goldlinie
  Karte (Rahmen + Fläche) mit der Liste darin | Statuszeile | Tastenleiste
"""

# Smartys-Branding
BG = "#0b0e14"        # sehr dunkler Hintergrund (Fallback ohne Bild)
PANEL = "#11172a"     # Panel/Karte
CARD = "#141a2a"      # Kartenfläche
CARD_ALT = "#182034"  # Kartenfläche, zweite Ebene
BORDER = "#232c42"    # Rahmen
BORDER_HELL = "#2f3a56"  # Rahmen, betont
TEXT = "#e8eefc"      # Haupttext
MUTED = "#7c8aa8"     # gedämpfter Text
GOLD = "#ffc94d"      # Akzent/Gold
GOLD_DUNKEL = "#8a6d2a"  # Gold, abgedunkelt (Linien)
GREEN = "#6fcf9f"     # ok/aktiv
RED = "#ff9b9b"       # Fehler
BLUE = "#6fa8ff"      # Hinweis
SELECT_BG = "#2a3550" # Auswahl-Hintergrund (Liste)

# Untere Zeile (Tastenleiste, Fusstexte) in Referenz-Einheiten. Fernseher
# schneiden den unteren Bildrand oft ab; bei 682 war die Leiste auf manchen
# Geraeten kaum zu lesen. 0.5.42: alles am unteren Rand steht um dieselben
# 32 Einheiten hoeher.
FUSS_Y = 650
RAND_UNTEN = 32

# Layout der Senderliste in Referenz-Einheiten (1280x720): Listenhoehe,
# Kartenanfang und das Vorschaufenster (x, Abstand vom Kartenanfang, Breite,
# Hoehe). previewfit.py misst daraus, wo das Video auf dem Bild stehen muss.
LIST_H = 432
KARTE_Y = 146
VORSCHAU = (808, 2, 422, 237)

# Smartys-Logo im Kopf jeder Bildschirmseite: Kantenlaenge und Abstand zum
# rechten Rand in Referenz-Einheiten. Es steht oben rechts und bleibt
# ausserhalb des Videobilds (das Vorschaufenster beginnt erst bei KARTE_Y).
LOGO_B = 64
LOGO_Y = 34
LOGO_RAND = 46


def liste_geometrie(preview):
    """(list_x, list_w, karte_w, karte_y) der Senderliste."""
    karte_y = KARTE_Y
    if preview:
        list_x, list_w = 48, 744
    else:
        list_x, list_w = 48, 1150
    return list_x, list_w, list_w + 24, karte_y

# Farbtasten der Fernbedienung (für die Tastenleiste unten)
TASTE_ROT = "#d9534f"
TASTE_GRUEN = "#5cb85c"
TASTE_GELB = "#e0b34a"
TASTE_BLAU = "#5b8fd6"
TASTE_OK = "#8a93a8"

# Referenz-Auflösung, auf die alle Layouts ausgelegt sind
REF_W = 1280
REF_H = 720

_cached_size = None


def osd_size():
    """Liefert (breite, hoehe) der aktuellen OSD/Skin-Auflösung."""
    global _cached_size
    if _cached_size is not None:
        return _cached_size
    try:
        from enigma import getDesktop
        d = getDesktop(0)
        w = int(d.size().width())
        h = int(d.size().height())
    except Exception:
        w, h = REF_W, REF_H
    _cached_size = (w, h)
    return _cached_size


def scale(x):
    """Skaliert eine Referenz-Koordinate (1280x720) auf die echte Auflösung."""
    w, h = osd_size()
    return int(round(x * w / REF_W))


def scale_y(y):
    w, h = osd_size()
    return int(round(y * h / REF_H))


def font(size):
    """Schriftgrösse proportional skalieren."""
    w, h = osd_size()
    return int(round(size * w / REF_W))

# Senderlogo-Kasten in Bezugs-Pixeln (1280x720). Das Logo wird beim Laden in
# seinen Kasten eingepasst (picon.anzeige_datei), damit es nie unter die
# Schrift reicht. LOGO_KASTEN: Einblendung unten bei der Wiedergabe.
# LISTE_LOGO_KASTEN: Karte unter dem Vorschaufenster in der Senderliste.
LOGO_KASTEN = (84, 84)
LISTE_LOGO_KASTEN = (72, 72)


def logo_groesse(kasten=LOGO_KASTEN):
    """Pixelgrösse eines Senderlogo-Kastens für die jetzige Auflösung."""
    return (scale(kasten[0]), scale_y(kasten[1]))


def _images_dir():
    """Absoluter Pfad zum images-Verzeichnis (neben den Plugin-Modulen)."""
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")


def logo_x():
    """Linke Kante des Logos oben rechts in Referenz-Einheiten."""
    return REF_W - LOGO_RAND - LOGO_B


def logo_xml(z=2):
    """Das Smartys-Logo oben rechts als fertiges ePixmap-Stueck (Skin-XML)."""
    return (
        f'<ePixmap pixmap="{_images_dir()}/logo.png" '
        f'position="{scale(logo_x())},{scale_y(LOGO_Y)}" '
        f'size="{scale(LOGO_B)},{scale_y(LOGO_B)}" '
        f'alphatest="blend" transparent="1" zPosition="{z}" />'
    )


def mit_logo(skin):
    """Haengt das Logo oben rechts in einen selbst zusammengestellten Skin.

    Fuer Bildschirme, die ihr XML als eigenen Text bauen (Filme, Serien,
    Suche): sie bekommen dasselbe Logo wie alle uebrigen Bildschirme, ohne
    dass ihre Formatangaben angepasst werden muessen.
    """
    if not skin or "</screen>" not in skin:
        return skin
    return skin.replace("</screen>", logo_xml() + "</screen>", 1)


def _flaeche(x, y, w, h, farbe, z=1):
    """Einfarbige Fläche (Rahmen, Karte, Kante)."""
    return (
        f'<eLabel position="{scale(x)},{scale_y(y)}" '
        f'size="{scale(w)},{scale_y(h)}" backgroundColor="{farbe}" '
        f'zPosition="{z}" />'
    )


def _text(x, y, w, h, inhalt, groesse, farbe, halign="left", z=2, fett=False):
    """Fester Text (Titel, Hinweise)."""
    return (
        f'<eLabel text="{inhalt}" position="{scale(x)},{scale_y(y)}" '
        f'size="{scale(w)},{scale_y(h)}" font="Regular;{font(groesse)}" '
        f'foregroundColor="{farbe}" backgroundColor="{BG}" '
        f'halign="{halign}" valign="center" transparent="1" zPosition="{z}" />'
    )


def _widget(name, x, y, w, h, groesse, farbe, halign="left", z=2):
    """Vom Code befüllbares Text-Widget."""
    return (
        f'<widget name="{name}" position="{scale(x)},{scale_y(y)}" '
        f'size="{scale(w)},{scale_y(h)}" font="Regular;{font(groesse)}" '
        f'foregroundColor="{farbe}" backgroundColor="{BG}" '
        f'halign="{halign}" valign="center" transparent="1" zPosition="{z}" />'
    )


def tastenleiste(eintraege, y=None, dynamisch=()):
    """Farbige Tasten-Hinweise: [("ROT", "Aufnahme"), (GRÜN", "OK"), …].

    Jede Taste bekommt ein farbiges Quadrat mit Kürzel und den Text daneben.
    Erwartet eine Liste aus (farbe, kuerzel, text); farbe ist ein Farbwert
    aus diesem Modul oder None (= neutrale Taste).

    dynamisch: Kuerzel, deren Beschriftung der Screen zur Laufzeit aendern
    will ("GELB" -> "Einblenden"). Fuer diese wird ein Widget
    "taste_<kuerzel>" gebaut statt eines festen Labels; der Screen muss es
    mit self["taste_gelb"] = Label(...) setzen.
    """
    if not eintraege:
        return ""
    if y is None:
        y = FUSS_Y
    dyn = set(d.upper() for d in (dynamisch or ()))
    teile = []
    x = 48
    for farbe, kuerzel, beschriftung in eintraege:
        farbe = farbe or MUTED
        breite_kuerzel = max(38, 7 * len(kuerzel))
        teile.append(_flaeche(x, y + 1, breite_kuerzel, 22, farbe, z=2))
        teile.append(_text(x, y, breite_kuerzel, 24, kuerzel, 13, "#0b0e14",
                           halign="center", z=3))
        text_w = max(60, 8 * len(beschriftung))
        if kuerzel.upper() in dyn:
            teile.append(_widget("taste_%s" % kuerzel.lower().replace("ü", "ue"),
                                 x + breite_kuerzel + 10, y, text_w, 24,
                                 14, TEXT, z=3))
        else:
            teile.append(_text(x + breite_kuerzel + 10, y, text_w, 24,
                               beschriftung, 14, TEXT, z=3))
        x += breite_kuerzel + 10 + text_w + 26
    return "".join(teile)


def build_skin(name, logo=True, list_h=None, extra_widgets="", preview=False,
               footer="", epg=False, picon=False, tasten=None, karte=True,
               tasten_dynamisch=(), liste=True):
    """Baut einen vollständigen Vollbild-Skin.

    Alle Koordinaten in Referenz-Einheiten (1280x720) und werden skaliert.
    list_h: Hoehe der Liste in Referenz-Einheiten (Standard 400).
    preview: Pig-Fenster (Live-Vorschau) oben rechts einblenden.
    footer: Tasten-Hinweise als Text (alt); tasten: farbige Leiste (neu).
    epg: EPG-Label (Jetzt/Danach) für den markierten Sender.
    picon: Senderlogo-Pixmap (markierter Sender).
    karte: Liste auf eine Karte (Rahmen + Fläche) legen.
    """
    if list_h is None:
        # Vielfaches der Zeilenhoehe (48), damit unten kein Eintrag
        # angeschnitten wird: 9 Zeilen.
        list_h = LIST_H
    w, h = osd_size()

    teile = []

    # Hintergrundbild
    teile.append(
        f'<ePixmap pixmap="{_images_dir()}/background.png" position="0,0" '
        f'size="{w},{h}" alphatest="off" zPosition="-1" />'
    )

    # Goldkante am linken Bildrand — Markenzeichen, gibt dem Bild Halt
    teile.append(_flaeche(0, 0, 5, 720, GOLD, z=2))

    # Kopfbereich: Logo oben rechts (ausserhalb des Videobilds), Titel links.
    if logo:
        teile.append(logo_xml())
    titel_x = 48
    teile.append(_text(titel_x, 28, 520, 44, "Smartys IPTV", 30, GOLD))
    teile.append(_widget("header", titel_x, 74, 1100, 30, 20, TEXT))
    teile.append(_widget("subtitle", titel_x, 102, 1100, 22, 14, MUTED))
    # Goldlinie unter dem Kopf
    teile.append(_flaeche(titel_x, 128, 148, 3, GOLD, z=2))
    teile.append(_flaeche(titel_x + 156, 129, 420, 1, BORDER_HELL, z=2))

    # Karte hinter der Liste
    list_x, list_w, karte_w, karte_y = liste_geometrie(preview)

    if karte:
        teile.append(_flaeche(list_x - 12, karte_y, karte_w, list_h + 24, BORDER, z=1))
        teile.append(_flaeche(list_x - 11, karte_y + 1, karte_w - 2, list_h + 22, CARD, z=1))

    # Pig-Vorschau rechts
    if preview:
        # Video-Vorschau: Source direkt, ohne render, mit alphatest — so
        # wird der Bereich aus der OSD-Ebene ausgespart und das laufende
        # Video scheint durch.
        teile.append(
            f'<widget source="session.VideoPicture" render="Pig" '
            f'position="{scale(VORSCHAU[0])},{scale_y(karte_y + VORSCHAU[1])}" '
            f'size="{scale(VORSCHAU[2])},{scale_y(VORSCHAU[3])}" '
            f'backgroundColor="#ff000000" zPosition="5" />'
        )
        # Uhrzeit oben rechts, aber links neben dem Logo: das Logo steht seit
        # 0.5.45 oben rechts, deshalb endet die Uhr 16 Einheiten davor.
        teile.append(_widget("uhr", 808, 28, logo_x() - 16 - 808, 44, 32, TEXT,
                             halign="right"))

    # Liste
    # liste=False: ein Bildschirm ohne Liste (zum Beispiel die Paarung) bekommt
    # kein Listengadget — sonst sucht Enigma2 beim Aufbauen vergeblich danach.
    if liste:
        teile.append(
            f'<widget name="list" position="{scale(list_x)},{scale_y(karte_y + 12)}" '
            f'size="{scale(list_w)},{scale_y(list_h)}" render="Listbox" '
            f'itemHeight="{scale_y(48)}" scrollbarMode="showOnDemand" '
            f'foregroundColor="{TEXT}" foregroundColorSelected="{GOLD}" '
            f'backgroundColor="{CARD}" backgroundColorSelected="{SELECT_BG}" '
            f'transparent="1" zPosition="2" />'
        )

    # Senderlogo + Programm des markierten Senders
    if picon:
        if preview:
            # Programm unter dem Vorschaufenster: Logo, aktueller Titel,
            # Laufzeitbalken, Danach-Titel, so breit wie das Vorschaufenster
            # und ohne eigenes Feld. Der Inhalt steht mit Abstand in einem
            # Bereich, der so hoch ist wie das Vorschaufenster, mittig.
            info_x, info_y, info_w, info_h = 808, 397, 422, 237
            logo_b, logo_h = logo_groesse(LISTE_LOGO_KASTEN)
            # Auf Wunsch ohne eigenes Feld: Der Hintergrund bleibt voll zu
            # sehen; nur Logo, Titel, Balken und Danach-Titel stehen dort.
            # Die Titelzeilen sind zwei Zeilen hoch: Lange Sendungstitel
            # brechen um, statt abgeschnitten zu werden.
            ein_x, ein_w = info_x + 10, info_w - 20
            jetzt_h, danach_h = 52, 48
            block_h = LISTE_LOGO_KASTEN[1] + 6 + jetzt_h + 6 + 8 + 6 + danach_h
            block_y = info_y + (info_h - block_h) // 2
            teile.append(
                f'<widget name="picon" position="{scale(info_x + (info_w - LISTE_LOGO_KASTEN[0]) // 2)},'
                f'{scale_y(block_y)}" size="{logo_b},{logo_h}" '
                f'alphatest="blend" transparent="1" zPosition="2" />'
            )
            teile.append(_widget("epg", ein_x, block_y + LISTE_LOGO_KASTEN[1] + 6,
                                 ein_w, jetzt_h, 16, GOLD))
            teile.append(
                f'<widget name="epg_progress" position="{scale(ein_x)},'
                f'{scale_y(block_y + LISTE_LOGO_KASTEN[1] + 6 + jetzt_h + 6)}" '
                f'size="{scale(ein_w)},{scale_y(8)}" '
                f'foregroundColor="{GOLD}" backgroundColor="{BORDER_HELL}" '
                f'zPosition="2" />'
            )
            teile.append(_widget("epg_next", ein_x,
                                  block_y + LISTE_LOGO_KASTEN[1] + 6 + jetzt_h + 6 + 8 + 6,
                                  ein_w, danach_h, 14, TEXT))
        else:
            logo_b, logo_h = logo_groesse()
            teile.append(
                f'<widget name="picon" position="{scale(48)},{scale_y(596)}" '
                f'size="{logo_b},{logo_h}" alphatest="blend" '
                f'transparent="1" zPosition="2" />'
            )

    # EPG-Zeile — mit Vorschaufenster steht sie in der Infokarte darunter,
    # sonst als grosse goldene Zeile unter der Liste.
    if epg:
        if preview and picon:
            pass  # Widgets stehen schon in der Infokarte
        else:
            epg_x = 146 if picon else 48
            teile.append(_widget("epg", epg_x, 596, 1086, 56, 20, GOLD))

    # Statuszeile
    teile.append(_widget("status", 48, karte_y + list_h + 34, 1184, 26, 15, MUTED, halign="center"))

    # Tastenleiste (neu) oder alter Footer-Text
    if tasten:
        teile.append(tastenleiste(tasten, dynamisch=tasten_dynamisch))
    elif footer:
        teile.append(_text(48, FUSS_Y - 4, 1184, 30, footer, 15, MUTED))

    if extra_widgets:
        teile.append(extra_widgets)

    return (
        f'<screen name="{name}" position="0,0" size="{w},{h}" '
        f'backgroundColor="{BG}" flags="wfNoBorder">'
        + "".join(teile) +
        '</screen>'
    )
