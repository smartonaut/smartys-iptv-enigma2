# -*- coding: utf-8 -*-
"""Smartys IPTV — Senderlogo/Cover Downloader mit Cache.

Lädt stream_icon/Cover und speichert sie IMMER als PNG. VOD-Cover sind
meist JPEG (tmdb.org); LoadPixmap rendert aber nur PNG zuverlässig,
deshalb werden JPEGs per ffmpeg nach PNG konvertiert.

Senderlogos kommen in beliebigen Grössen daher und würden in ihrer
Originalgrösse unter die Schrift der Anzeige reichen. Für jeden
Anzeige-Kasten wird deshalb eine eingepasste Kopie erstellt
(anzeige_datei): Seitenverhältnis bleibt, Bild mittig, Rand
durchsichtig.
"""

import os
import re
import subprocess
import threading
import urllib.request

from .api import ssl_context

CACHE_DIR = "/tmp/smartys_picons"

PNG_KENNUNG = b"\x89PNG\r\n\x1a\n"

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/145.0.0.0 Safari/537.36")

_queue = []
_lock = threading.Lock()
_worker = None
# Weckt den Lader-Thread, sobald ein Bild angefragt ist.
_wakeup = threading.Event()
# URLs, deren Download einmal fehlgeschlagen ist — nicht bei jedem
# Selection-Change erneut (8s Timeout) versuchen.
_failed = set()
# Kasten-Kopien, die nicht erstellt werden konnten — in dieser Sitzung nicht
# bei jedem Markieren erneut ansetzen.
_skalierfehler = set()


def _ensure_cache():
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
    except Exception:
        pass


def logo_path(stream_id):
    return os.path.join(CACHE_DIR, "%s.png" % stream_id)


def skaliert_path(stream_id, groesse):
    """Datei, in der das Logo für den Anzeige-Kasten (Breite, Höhe) passt."""
    return os.path.join(CACHE_DIR, "%s_%dx%d.png"
                        % (stream_id, int(groesse[0]), int(groesse[1])))


def _ist_png(pfad):
    """True, wenn die Datei vorhanden und ein PNG ist."""
    try:
        with open(pfad, "rb") as f:
            return f.read(8) == PNG_KENNUNG
    except OSError:
        return False


def has_logo(stream_id):
    return _ist_png(logo_path(stream_id))


# --- Picons des Receivers ---------------------------------------------------
# Enigma2 legt die Senderlogos der eigenen Sender (Picons) in einem Ordner
# „picon“ ab, auf der Box oder auf einem Datentraeger. Die Datei heißt wie die
# Senderadresse (Felder mit Unterstrich) oder wie der Sendername in
# Kleinbuchstaben — dieselben Formen sucht der Picon-Renderer von Enigma2.
# Die Platzhalter („default.png“) der Skins sind keine Senderlogos.
PICON_ENDUNGEN = (".png", ".jpg")
_SCHLECHTE_ZEICHEN = str.maketrans({z: "_" for z in '\\/:*?"<>|'})
_QLITAET_AM_ENDE = re.compile(r"(fhd|uhd|hd|sd|4k)$")
_ordner = None


def picon_ordner():
    """Vorhandene Picon-Ordner des Receivers (einmal je Lauf ermittelt)."""
    global _ordner
    if _ordner is not None:
        return _ordner
    import glob
    erg = []
    kandidaten = (["/usr/share/enigma2/picon", "/data/picon"]
                  + sorted(glob.glob("/media/*/picon")) + sorted(glob.glob("/mnt/*/picon")))
    for pfad in kandidaten:
        try:
            namen = os.listdir(pfad)
        except OSError:
            continue
        if any(n.lower().endswith(PICON_ENDUNGEN) and n.lower() != "default.png"
               for n in namen):
            erg.append(pfad)
    _ordner = erg
    return erg


def _picon_namen(ref, name):
    """Dateinamen (ohne Endung), unter denen das Picon eines Senders liegen
    kann: Senderadresse in den Formen des Renderers, dann der Name."""
    erg = []

    def dazu(wert):
        wert = str(wert or "").strip()
        if wert and wert not in erg:
            erg.append(wert)
    felder = str(ref or "").split(":", 10)[:10]
    if len(felder) >= 10:
        dazu("_".join(felder))
        if not felder[6].endswith("0000"):
            f = list(felder)
            f[6] = f[6][:-4] + "0000"  # Unter-Netz aus dem Namensraum
            dazu("_".join(f))
    sauber = str(name or "").translate(_SCHLECHTE_ZEICHEN).strip().rstrip(". ").lower()
    if sauber and "sid 0x" not in sauber:
        legacy = re.sub(r"[^a-z0-9]", "", sauber.replace("&", "and").replace("+", "plus").replace("*", "star"))
        for stamm in (sauber, legacy):
            dazu(stamm)
            ohne = _QLITAET_AM_ENDE.sub("", stamm).strip()
            if ohne:
                dazu(ohne)
    return erg


def lokales_logo(ref, name, ordner=None):
    """Pfad zum Picon eines eigenen Senders der Box, oder None."""
    try:
        namen = _picon_namen(ref, name)
        for pfad in (picon_ordner() if ordner is None else ordner):
            for stamm in namen:
                for endung in PICON_ENDUNGEN:
                    datei = os.path.join(pfad, stamm + endung)
                    if os.path.isfile(datei):
                        return datei
    except Exception:
        pass
    return None


def _aus_datei(quelle, ziel):
    """Übernimmt eine Bilddatei des Receivers (Picon) als PNG in den Cache."""
    try:
        with open(quelle, "rb") as f:
            data = f.read()
        if not data:
            return None
        if data[:8] != PNG_KENNUNG:
            data = _ffmpeg_to_png(data, ziel[:-4])
        if not data or data[:8] != PNG_KENNUNG:
            return None
        tmp = ziel + ".part"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, ziel)
        return ziel
    except Exception:
        return None


def _ffmpeg_bild(quelle, ziel, filter_=None):
    """Wandelt eine Bilddatei mit ffmpeg in ein PNG um; True bei Erfolg."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", quelle]
    if filter_:
        cmd += ["-vf", filter_]
    cmd += ["-frames:v", "1", "-pix_fmt", "rgba", ziel]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        proc.wait(timeout=20)
        return proc.returncode == 0 and _ist_png(ziel)
    except Exception:
        return False


def _ffmpeg_to_png(data, base, size=None):
    """Wandelt Bild-Bytes (JPEG, WebP, GIF ...) per ffmpeg in PNG-Bytes um,
    optional auf die Zielgröße gestreckt (scale=W:H). None bei Misserfolg."""
    quelle = base + ".tmp.img"
    png = base + ".tmp.png"
    try:
        with open(quelle, "wb") as f:
            f.write(data)
        filter_ = None
        if size:
            filter_ = "scale=%d:%d" % (int(size[0]), int(size[1]))
        if _ffmpeg_bild(quelle, png, filter_):
            with open(png, "rb") as f:
                return f.read()
    except Exception:
        pass
    finally:
        for tmp in (quelle, png):
            try:
                os.remove(tmp)
            except Exception:
                pass
    return None


def _skalieren(quelle, ziel, groesse):
    """Passt ein Logo in den Anzeige-Kasten (Breite, Höhe) ein: Das
    Seitenverhältnis bleibt, das Bild liegt mittig, der Rand ist
    durchsichtig. Gibt den Zielpfad zurück, oder None."""
    breite, hoehe = int(groesse[0]), int(groesse[1])
    if breite <= 0 or hoehe <= 0:
        return None
    _ensure_cache()
    filter_ = ("scale=%d:%d:force_original_aspect_ratio=decrease,"
               "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black@0.0"
               % (breite, hoehe, breite, hoehe))
    # Endung .png noetig: daran erkennt ffmpeg das Ausgabeformat.
    tmp = ziel + ".tmp.png"
    try:
        if _ffmpeg_bild(quelle, tmp, filter_):
            os.replace(tmp, ziel)
            return ziel
    except Exception:
        pass
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    return None


def _download(icon_url, stream_id, size=None):
    """Lädt ein Bild synchron (mit Cache), speichert immer als PNG."""
    path = logo_path(stream_id)
    if _ist_png(path):
        return path
    if os.path.exists(path):
        # Frühere Fassungen haben auch fremde Bildformate unter .png ablegt.
        try:
            os.remove(path)
        except OSError:
            pass
    _ensure_cache()
    if os.path.isfile(str(icon_url)):
        # Ein Picon des Receivers liegt als Datei vor, nicht als Adresse.
        return _aus_datei(icon_url, path)
    try:
        with _lock:
            if icon_url in _failed:
                return None
    except Exception:
        pass
    try:
        req = urllib.request.Request(icon_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8, context=ssl_context()) as r:
            data = r.read()
        if not data:
            return None
        if data[:8] != PNG_KENNUNG:
            data = _ffmpeg_to_png(data, os.path.join(CACHE_DIR, str(stream_id)),
                                  size)
        if not data or data[:8] != PNG_KENNUNG:
            return None
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return path
    except Exception:
        try:
            with _lock:
                _failed.add(icon_url)
            try:
                os.remove(path + ".part")
            except OSError:
                pass
        except Exception:
            pass
        return None


def _worker_loop():
    while True:
        with _lock:
            item = _queue.pop(0) if _queue else None
        if item is None:
            # Schlafen, bis ein Bild angefragt ist (hoechstens eine halbe
            # Sekunde), statt staendig nachzusehen.
            _wakeup.wait(0.5)
            _wakeup.clear()
            continue
        icon_url, stream_id = item[0], item[1]
        size = item[2] if len(item) > 2 else None
        groesse = item[3] if len(item) > 3 else None
        try:
            if icon_url:
                _download(icon_url, stream_id, size)
            if groesse:
                quelle = logo_path(stream_id)
                ziel = skaliert_path(stream_id, groesse)
                if (_ist_png(quelle) and not _ist_png(ziel)
                        and not _skalieren(quelle, ziel, groesse)):
                    with _lock:
                        _skalierfehler.add(ziel)
        except Exception:
            pass


def clear_cache():
    """Loescht nur die Logo-Dateien; Lines und Einstellungen bleiben."""
    global _queue, _failed, _skalierfehler
    with _lock:
        _queue = []
        _failed = set()
        _skalierfehler = set()
    try:
        for name in os.listdir(CACHE_DIR):
            path = os.path.join(CACHE_DIR, name)
            if os.path.isfile(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
    except OSError:
        pass


def request(icon_url, stream_id, size=None, groesse=None):
    """Fordert das Laden eines Bildes an (asynchron, nicht blockierend).

    size: optionale Zielgroesse (Breite, Hoehe) fuer Covers, die per
    ffmpeg skaliert werden.
    groesse: optionaler Anzeige-Kasten (Breite, Hoehe), in den das Bild
    nach dem Laden eingepasst wird (siehe anzeige_datei).
    """
    global _worker
    if not stream_id:
        return
    if groesse is None and (not icon_url or has_logo(stream_id)):
        return
    with _lock:
        # Keine Duplikate in die Queue legen (sonst lädt der Worker dieselbe
        # fehlgeschlagene URL bei jedem Selection-Change erneut und immer wieder).
        if not any(item[0] == icon_url and item[1] == stream_id
                   and (len(item) < 4 or item[3] == groesse)
                   for item in _queue):
            if groesse is None:
                _queue.append((icon_url, stream_id, size, groesse))
            else:
                # Anzeige-Kopien nach vorne: Der Sender, auf dem die Markierung
                # gerade steht, soll nicht hinter anderen warten.
                _queue.insert(0, (icon_url, stream_id, size, groesse))
    _wakeup.set()
    if _worker is None:
        _worker = threading.Thread(target=_worker_loop, daemon=True)
        _worker.start()


def anzeige_datei(icon_url, stream_id, groesse):
    """Pfad des Senderlogos, das in den Anzeige-Kasten passt — oder None.

    Fehlt das Logo oder seine eingepasste Kopie, wird das im Hintergrund
    nachgeholt; der Aufrufer sieht nach kurzer Zeit erneut nach.
    """
    if not stream_id or not groesse:
        return None
    ziel = skaliert_path(stream_id, groesse)
    if _ist_png(ziel):
        return ziel
    with _lock:
        fehlgeschlagen = ziel in _skalierfehler
    if not fehlgeschlagen:
        request(icon_url, stream_id, groesse=groesse)
    return None
