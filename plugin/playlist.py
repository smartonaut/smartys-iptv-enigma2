# -*- coding: utf-8 -*-
"""Smartys IPTV — eigene Wiedergabeliste (M3U) direkt von der Box.

Der Nutzer bringt seine M3U-Datei selbst auf die Box: per FTP in den Ordner
ORDNER oder ueber die Hochladen-Seite des Pairing-Screens (im Browser auf PC
oder Handy; die Adresse steht im Fernseher). Das Plugin liest die Datei direkt
von der Box — ohne Anmeldung, ohne Panel. Die Sender erscheinen in der
gewohnten Senderliste, gruppiert nach "group-title". Das Programm (EPG) kommt
aus dem EPG-Cache der Box; die Abfrage bei einem Anbieter entfaellt.

Dieses Modul liest nur Dateien und baut keine Netzwerkverbindung auf.
"""

import os
import re
import zlib

from . import _
from .api import ApiError

ORDNER = "/etc/enigma2/smartysiptv-playlist"
ENDUNGEN = (".m3u", ".m3u8")
# Eine Wiedergabeliste hat meist wenige MB; 32 MB lassen auch grosse Listen Platz.
MAX_GROESSE = 32 * 1024 * 1024
# Sender ohne Gruppenangabe landen in dieser Gruppe. Der Name ist zugleich der
# Schluessel fuer das Ein- und Ausblenden und bleibt deshalb unuebersetzt;
# angezeigt wird er ueber _().
OHNE_GRUPPE = "Sonstige"


def ordner():
    """Der Ordner fuer Wiedergabelisten; wird angelegt, wenn er fehlt.

    Rueckgabe: Pfad, oder None, wenn er nicht anlegbar ist.
    """
    try:
        if not os.path.isdir(ORDNER):
            os.makedirs(ORDNER)
        return ORDNER
    except Exception:
        return None


def dateien():
    """Alle Wiedergabelisten im Ordner, alphabetisch: [(Name, Pfad), ...].

    Name ist der Dateiname ohne Endung; er erscheint so im Hauptmenü.
    Versteckte Dateien und temporäre Schreibdateien (Endung .tmp) zählen nicht.
    """
    try:
        namen = sorted(os.listdir(ORDNER))
    except Exception:
        return []
    funde = []
    for n in namen:
        stamm, endung = os.path.splitext(n)
        if stamm and not stamm.startswith(".") and endung.lower() in ENDUNGEN:
            funde.append((stamm, os.path.join(ORDNER, n)))
    return funde


def sicherer_name(name):
    """Macht aus einem beliebigen Dateinamen einen ungefaehrlichen fuer den Ordner.

    Nur der letzte Namensteil bleibt; alles ausser Buchstaben, Ziffern,
    Leerzeichen, Punkt, Bindestrich und Unterstrich wird ersetzt. Die Endung
    ist immer .m3u.
    """
    name = str(name or "").replace("\\", "/").split("/")[-1].strip()
    name = re.sub(r"[^\w\.\- ]", "_", name, flags=re.UNICODE)
    name = name.lstrip(".")[:60].strip() or _("Wiedergabeliste")
    if not name.lower().endswith(ENDUNGEN):
        name += ".m3u"
    return name


def ist_wiedergabeliste(text):
    """True, wenn der Text eine M3U-Wiedergabeliste ist."""
    kopf = text[:4096].lstrip("\ufeff").strip().lower()
    return kopf.startswith("#extm3u") or "#extinf" in text.lower()


def speichern(name, text):
    """Schreibt eine hochgeladene Wiedergabeliste in den Ordner.

    Rueckgabe: (ok, Meldung). Eine gleichnamige Datei wird ersetzt — so
    laesst sich eine Liste durch Hochladen der neuen Fassung erneuern.
    """
    ziel_ordner = ordner()
    if ziel_ordner is None:
        return False, _("Der Ordner für Wiedergabelisten konnte nicht angelegt werden.")
    if not ist_wiedergabeliste(text):
        return False, _("Das ist keine Wiedergabeliste (M3U). Die Datei muss mit #EXTM3U beginnen.")
    if len(text.encode("utf-8", "replace")) > MAX_GROESSE:
        return False, _("Die Datei ist zu groß (höchstens 32 MB).")
    pfad = os.path.join(ziel_ordner, sicherer_name(name))
    try:
        with open(pfad + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(pfad + ".tmp", pfad)
    except Exception as e:
        return False, _("Schreiben fehlgeschlagen: %s") % str(e)[:60]
    eintraege_ = eintraege(text)
    return True, _("Gespeichert als %s — %d Sender in %d Gruppen") % (
        os.path.basename(pfad), len(eintraege_), len({e["gruppe"] for e in eintraege_}))


def _attribute(text):
    """Attribute wie tvg-name="ZDF" group-title='News' logo=zdf.png als Wörterbuch."""
    erg = {}
    for m in re.finditer(r"([A-Za-z0-9\-_]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s,]+))", text):
        erg[m.group(1).lower()] = (m.group(2) or m.group(3) or m.group(4) or "").strip()
    return erg


def _extinf(zeile):
    """Zerlegt '#EXTINF:-1 k="v", Titel' in (Attribute, Titel).

    Das Trenn-Komma ist das erste Komma ausserhalb von Anfuehrungszeichen —
    Titel und Attribute duerfen sonst selbst Kommas enthalten.
    """
    rest = zeile[zeile.find(":") + 1:]
    schutz = ""
    for i, c in enumerate(rest):
        if schutz:
            if c == schutz:
                schutz = ""
        elif c in "\"'":
            schutz = c
        elif c == ",":
            return _attribute(rest[:i]), rest[i + 1:].strip().strip(",")
    return {}, rest.strip()


def eintraege(text):
    """Liest eine M3U-Datei zeilenweise: Liste von Sender-Eintraegen.

    Jeder Eintrag: {"name", "url", "logo", "gruppe", "epg_name", "user_agent"}.
    Die Reihenfolge der Liste bleibt erhalten. Ein Addresszeile ohne
    vorangestelltes #EXTINF hat keinen Namen und wird uebersprungen.
    """
    erg = []
    kandidat = None
    gruppe_offen = ""
    agent = ""
    nummer = 0
    for roh in text.splitlines():
        zeile = roh.strip().lstrip("\ufeff").strip()
        if not zeile:
            continue
        if zeile.startswith("#"):
            klein = zeile.lower()
            if klein.startswith("#extinf"):
                attrs, titel = _extinf(zeile)
                nummer += 1
                kandidat = {
                    "name": titel or "%s %d" % (_("Sender"), nummer),
                    "logo": attrs.get("tvg-logo", ""),
                    "gruppe": attrs.get("group-title", "") or gruppe_offen,
                    "epg_name": attrs.get("tvg-name") or attrs.get("tvg-id") or "",
                    "user_agent": agent,
                }
            elif klein.startswith("#extgrp:"):
                gruppe_offen = zeile.split(":", 1)[1].strip()
            elif klein.startswith("#extvlcopt:http-user-agent="):
                agent = zeile[zeile.find("=") + 1:].strip()
            continue
        if kandidat is None:
            continue
        kandidat["url"] = zeile.split()[0]
        if not kandidat["gruppe"]:
            kandidat["gruppe"] = gruppe_offen or OHNE_GRUPPE
        erg.append(kandidat)
        kandidat = None
    return erg


def _stream_id(url):
    """Feste Nummer fuer eine Adresse (positiv, unabhaengig von der Listenposition).

    Favoriten merken sich diese Nummer. Sie aus der Adresse zu rechnen hält
    die Favoriten auch gueltig, wenn die Liste neu sortiert oder neu
    hochgeladen wird.
    """
    return (zlib.crc32(url.encode("utf-8", "replace")) & 0x7FFFFFFF) or 1


class _Zugang(object):
    """Trat an die Stelle der Anbieter-Zugangsdaten: setzt Nummern in Adressen um."""

    def __init__(self, name, adressen):
        self.user = name
        self._adressen = adressen

    def stream_url(self, stream_id, ext="ts"):
        return self._adressen.get(stream_id, "")


class Quelle(object):
    """Eine lokale Wiedergabeliste als Senderquelle.

    Bietet dieselben Aufrufe wie die Anbieter-Schnittstelle, damit die
    Senderliste, die Gruppenübersicht und die Suche unverändert damit
    arbeiten. Filme und Serien gibt es in einer Wiedergabeliste nicht.
    """

    def __init__(self, name, liste):
        self.name = name
        self._liste = liste
        self._gruppen = []
        adressen = {}
        for e in liste:
            if e["gruppe"] not in self._gruppen:
                self._gruppen.append(e["gruppe"])
            e["stream_id"] = _stream_id(e["url"])
            adressen[e["stream_id"]] = e["url"]
        self.creds = _Zugang(name, adressen)

    def live_categories(self):
        erg = []
        for g in self._gruppen:
            erg.append({"category_id": g,
                        "category_name": _(g) if g == OHNE_GRUPPE else g})
        return erg

    def live_streams(self, category_id=None):
        erg = []
        for e in self._liste:
            if category_id not in (None, "", "__fav__") and e["gruppe"] != category_id:
                continue
            erg.append({"stream_id": e["stream_id"],
                        "name": e["name"],
                        "stream_icon": e["logo"],
                        "category_id": e["gruppe"],
                        "category_name": e["gruppe"],
                        "epg_name": e["epg_name"] or e["name"],
                        "url": e["url"]})
        return erg

    def short_epg(self, stream_id, limit=2):
        return None  # Das Programm kommt aus dem EPG-Cache der Box.

    def auth(self):
        raise ApiError(_("Eine Wiedergabeliste hat kein Anbieter-Konto."))

    def vod_categories(self):
        return []

    def vod_streams(self, category_id=None):
        return []

    def vod_info(self, vod_id):
        return {}

    def series_categories(self):
        return []

    def series_streams(self, category_id=None):
        return []

    def series_info(self, series_id):
        return {}

    def list_cache_get(self, key, sub=None):
        return None

    def list_cache_put(self, key, data, sub=None):
        pass

    def _list_cache_all(self):
        return {}


def lade(name):
    """Liest die Wiedergabeliste mit diesem Namen aus dem Ordner.

    Rueckgabe: Quelle, oder None, wenn es keine solche Datei (mehr) gibt.
    """
    for n, pfad in dateien():
        if n != name:
            continue
        try:
            with open(pfad, encoding="utf-8", errors="replace") as f:
                return Quelle(name, eintraege(f.read()))
        except Exception:
            return None
    return None


def api_fuer(cfg):
    """Die Senderquelle einer gewaehlten Wiedergabeliste — oder None.

    Die Bildschirme merken die Wahl im gemeinsamen Einstellungsobjekt
    (cfg.playlist_name, nicht gespeichert). Ohne Wahl steht hier None, und
    die Bildschirme fragen den Anbieter wie bisher.
    """
    name = getattr(cfg, "playlist_name", None) if cfg is not None else None
    if not name:
        return None
    return lade(name)
