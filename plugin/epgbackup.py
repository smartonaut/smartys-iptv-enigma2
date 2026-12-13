# -*- coding: utf-8 -*-
"""EPG vom eigenen Server, gepeichert auf der Box — und nur im Hintergrund geladen.

Reihenfolge der Quellen (0.5.39):
  1. Cache auf der Box (/etc/enigma2/smartysiptv_epg.json): Die Anzeige liest
     immer sofort daraus — Senderliste und Einblendung warten auf kein Netz.
     Befuellt wird er vom eigenen Server (panel.smartys.tech/epg/DE.xml).
  2. Provider-Line (short_epg): nur wenn der eigene Server den Sender nicht
     kennt oder nicht erreichbar ist.
  3. Rytec (epg.vuplus-community.net): nur wenn der eigene Server ganz ausfaellt.

Der Download laeuft im Hintergrund-Thread und wird alle 30 Minuten
angestossen, sofern der Server einen neueren Stand hat. lookup() liefert
(now_event, next_event) oder (None, None).
"""
import datetime
import gzip
import json
import lzma
import os
import re
import threading
import time
import urllib.request

try:
    import xml.etree.ElementTree as ET
except Exception:  # pragma: no cover
    ET = None

# Rytec-Quellen nach Land. Geladen wird nur, was gebraucht wird: die
# Laenderliste kommt aus den SICHTBAREN Gruppen (ausgeblendete Gruppen
# liefern kein EPG, ihre Sender werden nie angezeigt). Ohne Filter zog
# eine deutsche Box auch UK/NL/CH mit — mehrere MB fuer nichts.
# Belgien gibt es bei Rytec nicht (rytecBE_Basic -> HTTP 404); flaemische
# Sender stecken teilweise in der NL-Liste.
EPG_SOURCES = {
    "DE": ("http://epg.vuplus-community.net/rytecDE_Basic.xz",
           "http://epg.vuplus-community.net/rytecDE_Common.xz"),
    "AT": ("http://epg.vuplus-community.net/rytecAT_Basic.xz",),
    "CH": ("http://epg.vuplus-community.net/rytecCH_Basic.xz",),
    "NL": ("http://epg.vuplus-community.net/rytecNL_Basic.xz",),
    "BE": ("http://epg.vuplus-community.net/rytecNL_Basic.xz",),
    "UK": ("http://epg.vuplus-community.net/rytecUK_Basic.xz",),
}

# Gesetzt vom Plugin, sobald die sichtbaren Sender bekannt sind (Ländernamen
# aus den Sendernamen, z. B. "DE - Das Erste HD" -> DE). None = noch nicht
# bekannt, dann werden alle Quellen geladen.
_LAENDER = {"aktiv": None}


def laender_aus_sendern(namen):
    """Laenderkennungen aus Sendernamen ziehen ("DE - Das Erste HD" -> DE).

    Die IPTV-Listen praefixen fast jeden Sender mit dem Land. Was kein
    bekanntes Praefix hat, zaehlt nicht — dann wird fuer dieses Land
    nichts geladen, was bei reinen DE-Listen richtig ist.
    """
    gefunden = set()
    for name in namen or ():
        text = (name or "").strip().upper()
        if len(text) >= 3 and text[2] in "-| ":
            code = text[:2]
            if code in EPG_SOURCES:
                gefunden.add(code)
    return gefunden


def setze_laender(laender):
    """Merkt sich, fuer welche Laender EPG gebraucht wird.

    Wird beim Kategorien-Laden aufgerufen, sobald die sichtbaren Sender
    bekannt sind. Ein leerer Treffer laesst die Einstellung unveraendert —
    sonst wuerde ein einzelner fehlgeschlagener Abruf das EPG abschalten.
    """
    laender = [str(land).upper() for land in (laender or []) if land]
    laender = [land for land in laender if land in EPG_SOURCES]
    if laender:
        _LAENDER["aktiv"] = tuple(sorted(set(laender)))


CACHE_FILE = "/etc/enigma2/smartysiptv_epg.json"
# Wie oft der Stand im Hintergrund geprueft wird. Die Anzeige liest immer
# sofort aus dem Cache der Box (Senderliste und Einblendung); nur im
# Hintergrund wird nachgeladen: alle 30 Minuten. Sender bauen ihr Programm
# tagsueber um, ein ganztages gueltiger Cache zeigte dann veraltete
# Sendungen. Neu geladen wird nur, wenn der Server einen neueren Stand hat
# (Vergleich ueber die Kopfzeile Last-Modified) — sonst kostet die Pruefung
# nur einen Abruf ohne Download.
CACHE_TTL = 30 * 60
# Neben den Sendern steht unter diesem Schluessel der Stand der Datei.
# Normalisierte Sendernamen enthalten nie einen Unterstrich, es gibt also
# keine Ueberschneidung mit einem Sendernamen.
_META = "_meta"
# Fassung des Einlesens. Aendert sich die Art, wie die Datei entsteht, erhaelt
# sie eine neue Nummer; Dateien mit aelterer Nummer werden neu geladen, auch
# wenn der Server denselben Stand hat.
CACHE_FASSUNG = 2
PANEL_EPG_URL = "https://panel.smartys.tech/epg/DE.xml"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 Chrome/145.0.0.0 Safari/537.36")

_QUALITY = ("hd", "fhd", "sd", "uhd", "4k", "8k", "fullhd", "h265", "qhd",
            "hevc", "fhd+")

_index = {}        # norm_name -> [[start_ts, stop_ts, title], ...]
_last_modified = None   # Stand der geladenen Datei (Kopfzeile des Servers)
_ready = False
_loading = False
_lock = threading.Lock()
_timer = None      # Minuten-Takt fuer den Hintergrund-Nachlauf (Enigma2-Start)


def clean_display_title(t):
    """Bereinigt fuehrende Laender-Praefixe und Tags fuer die Bildschirmanzeige."""
    if not t:
        return ""
    s = str(t).strip()
    prev = ""
    while prev != s:
        prev = s
        s = re.sub(r"^(?:\[[^\]]{1,10}\]|\([^\)]{1,10}\)|\|[^\|]{1,10}\|)\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"^[A-Za-z]{2,4}\s*[-:|/•~]\s*", "", s)
        s = re.sub(r"^[A-Za-z]{2}-(?!([A-Za-z]{3,}\b))", "", s)
    return s.strip() or t


def normalize(name):
    """Normalisiert einen Kanalnamen fuer das Matching.

    'DE - DAS ERSTE HD' -> 'das erste'
    'Das Erste HD'      -> 'das erste'
    """
    if not name:
        return ""
    s = clean_display_title(name).lower()
    for a, b in (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    tokens = s.split()
    # Laendercode-Praefix am Anfang entfernen (de, at, ch, be, nl, ...)
    if len(tokens) >= 2 and len(tokens[0]) in (2, 3) and tokens[0].isalpha():
        tokens = tokens[1:]
    # Qualitaets-Suffixe am Ende entfernen
    while tokens and tokens[-1] in _QUALITY:
        tokens.pop()
    return " ".join(tokens)


def _parse_ts(text):
    """'20261011051500 +0200' -> epoch-Sekunden."""
    try:
        # Die angegebene Zeitzone (+0100) mitrechnen: mktime() wuerde sie
        # verwerfen und die Zeit als Ortszeit der Box lesen (eine Stunde daneben).
        return int(datetime.datetime.strptime(
            text, "%Y%m%d%H%M%S %z").timestamp())
    except Exception:
        return None


def _parse_xz_stream(stream):
    """Parst einen geoeffneten XMLTV-Stream (xz-dekomprimiert oder HTTP)."""
    if ET is None:
        return {}
    result = {}
    ersatz = {}       # Eintraege mit Zahlen-Kennung (z. B. 76614)
    channels = {}      # Kennung -> (Suchschluessel, ist_Zahl)
    for _event, elem in ET.iterparse(stream, events=("end",)):
        tag = elem.tag
        if tag == "channel":
            dn = elem.find("display-name")
            if dn is not None and dn.text:
                cid = elem.get("id")
                channels[cid] = (normalize(dn.text), cid is not None and cid.isdigit())
        elif tag == "programme":
            ch = elem.get("channel")
            start = _parse_ts(elem.get("start") or "")
            stop = _parse_ts(elem.get("stop") or "")
            ti = elem.find("title")
            title = ti.text if ti is not None and ti.text else ""
            # Platzhalter ohne Programm ("No Data") zaehlen nicht als Sendung:
            # sonst zeigt die Anzeige "No Data" statt eines echten Titels und
            # die Anbieter-Line als Rueckfall gar nicht mehr greift.
            if title.strip().lower() in ("no data", "nodata", "n/a"):
                title = ""
            ziel = channels.get(ch)
            if ziel and ziel[0] and start is not None and stop is not None and title:
                (ersatz if ziel[1] else result).setdefault(ziel[0], []).append((start, stop, title))
            # Text NACH Zugriff loeschen, dann Element freigeben.
            elem.clear()
    # Die Datei fuehrt manche Sender zweimal (z. B. "sixx.de" und "76614"),
    # mit um Minuten versetzten Zeitplaenen. Gemischt wuerde "Jetzt" mal den
    # falschen treffen. Es gilt die Kennung mit Namen; Zahlen-Kennungen
    # fuellen nur Sender, die sonst fehlen (Vergleich mit der Anbieter-Line
    # am 13.12.2026: 25 zu 5 Treffer, Widersprueche je Sender 161 -> 12).
    for key, eintraege in ersatz.items():
        if key not in result:
            result[key] = eintraege
    return result


def _quellen():
    """URLs der Quellen, die fuer die aktiven Laender gebraucht werden."""
    laender = _LAENDER["aktiv"]
    if not laender:
        laender = tuple(EPG_SOURCES.keys())
    urls = []
    for land in laender:
        for url in EPG_SOURCES.get(land, ()):
            if url not in urls:      # NL deckt auch BE ab — nicht doppelt laden
                urls.append(url)
    return urls


def _download_panel():
    """Laedt das EPG des eigenen Servers und parst den XMLTV-Stream direkt.

    Kein Zwischenspeichern der grossen XML-Datei: ET.iterparse liest aus der
    HTTP-Antwort und haelt nur die kompakten Sendungs-Tupel im Speicher.
    Rueckgabe: (index, stand) mit dem Stand aus der Kopfzeile "Last-Modified"
    des Servers; None, wenn der Server keinen neueren Stand hat; ({}, None)
    wenn der Abruf scheitert.
    """
    if ET is None:
        return {}, None
    try:
        # Komprimiert anfordern: rund 6 MB statt 39 MB je Neuladen.
        req = urllib.request.Request(
            PANEL_EPG_URL,
            headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
        # Fuer das eigene Panel bleibt die TLS-Zertifikatspruefung aktiv.
        with urllib.request.urlopen(req, timeout=45) as response:
            stand = response.headers.get("Last-Modified")
            if stand and stand == _last_modified:
                # Kein neuerer Stand: nichts laden, der Cache gilt weiter.
                return None
            if "gzip" in (response.headers.get("Content-Encoding") or "").lower():
                # urllib packt nicht selbst aus: den Datenstrom vor dem
                # Einlesen dekomprimieren (stueckweise, ohne alles zu halten).
                stream = gzip.GzipFile(fileobj=response, mode="rb")
            else:
                stream = response
            return _parse_xz_stream(stream), stand
    except Exception as e:
        print("[SmartysIPTV] Panel-EPG fehlgeschlagen: %r" % e)
        return {}, None


def _download_and_parse(path):
    """Laedt die benoetigten Quellen (Streaming-Dekompression), baut den Index."""
    merged = {}
    tmp = path + ".tmp"
    for url in _quellen():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
            with open(tmp, "wb") as f:
                f.write(data)
            with lzma.open(tmp, "rb") as stream:
                neu = _parse_xz_stream(stream)
            for name, zeilen in neu.items():
                alt_v = merged.get(name)
                if alt_v is None or len(zeilen) > len(alt_v):
                    merged[name] = zeilen
        except Exception as e:
            print("[SmartysIPTV] EPG-Quelle fehlgeschlagen %s: %r" % (url, e))
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass
    return merged


def ensure_loaded():
    """Startet den Lade-Thread, falls noetig. Blockiert nicht."""
    global _loading
    with _lock:
        if _ready or _loading:
            return
        _loading = True
    t = threading.Thread(target=_worker, daemon=True)
    t.start()


def _cache_frisch():
    """True, wenn die Cache-Datei juenger als CACHE_TTL (30 Minuten) ist."""
    try:
        return time.time() - os.stat(CACHE_FILE).st_mtime <= CACHE_TTL
    except OSError:
        return False


def refresh_if_stale():
    """Hintergrund-Nachlauf: Ist der Stand aelter als 30 Minuten, wird er neu geladen.

    Der alte Index bleibt bis zum fertigen Neuladen verfuegbar — die Anzeige
    blockiert nicht. Laeuft jede Minute (Start-Timer, siehe
    starte_aktualisierung) und beim Markieren eines Senders; ohne fällige
    Erneuerung kostet ein Aufruf nur einen Datei-Zeitvergleich.
    """
    global _loading
    try:
        with _lock:
            if _loading:
                return
            geladen = _ready
        if not os.path.exists(CACHE_FILE):
            ensure_loaded()
            return
        if not geladen:
            ensure_loaded()
            return
        if _cache_frisch():
            return
        with _lock:
            _loading = True
        threading.Thread(target=_worker, daemon=True).start()
    except Exception as e:
        print("[SmartysIPTV] EPG-Hintergrund-Nachlauf: %r" % (e,))


def starte_aktualisierung():
    """Laesst den Hintergrund-Nachlauf laufen: jede Minute eine Pruefung, ob
    der Stand aelter als 30 Minuten ist — dann wird im Hintergrund neu
    geladen.

    Einmal beim Enigma2-Start aufrufen (im Hauptthread). Der Timer bleibt
    auch bestehen, wenn das Plugin geschlossen ist.
    """
    global _timer
    if _timer is not None:
        return
    try:
        from enigma import eTimer
        timer = eTimer()
        timer.callback.append(refresh_if_stale)
        timer.start(60000)
        _timer = timer
    except Exception as e:
        print("[SmartysIPTV] EPG-Nachlauf-Timer nicht gestartet: %r" % (e,))


def _schreibe_cache(index, stand):
    """Schreibt den Index samt Stand-Angabe atomar in die Cache-Datei."""
    try:
        daten = dict(index)
        daten[_META] = {"stand": stand, "zeit": int(time.time()), "fassung": CACHE_FASSUNG}
        with open(CACHE_FILE + ".tmp", "w") as f:
            json.dump(daten, f, separators=(",", ":"))
        os.replace(CACHE_FILE + ".tmp", CACHE_FILE)
    except Exception as e:
        print("[SmartysIPTV] EPG-Cache schreiben fehlgeschlagen: %r" % e)


def _worker():
    global _ready, _loading, _index, _last_modified
    try:
        # Das Neuladen laeuft neben dem Fernsehen: niedrige Prioritaet, damit
        # die Wiedergabe den Prozessor behaelt (wirkt auf Linux nur fuer
        # diesen Faden).
        try:
            os.nice(5)
        except Exception:
            pass
        # Vorhandener Stand zuerst in den Speicher — auch ein aelterer: Die
        # Anzeige soll sofort etwas haben, waehrend im Hintergrund neu
        # geladen wird.
        _load_cache()
        with _lock:
            if _index:
                _ready = True
        if not _cache_frisch():
            neu = _download_panel()
            if neu is None:
                # Der Server hat keinen neueren Stand: Cache gilt weiter, nur
                # die Zeitmarke erneuern (sonst wuerde jede Minute neu geprueft
                # und jedes Mal die Datei geladen).
                try:
                    if os.path.exists(CACHE_FILE):
                        os.utime(CACHE_FILE, None)
                    else:
                        _schreibe_cache(_index, _last_modified)
                except Exception as e:
                    print("[SmartysIPTV] EPG-Cache Zeitmarke: %r" % (e,))
            else:
                merged, stand = neu
                if not merged:
                    # Der eigene Server liefert nichts: Rytec als Rueckfall.
                    # Der Stand bleibt unbekannt, damit der eigene Server beim
                    # naechsten Lauf wieder zuerst versucht wird.
                    merged = _download_and_parse(CACHE_FILE)
                    stand = None
                if merged:
                    with _lock:
                        _index = merged
                        _last_modified = stand
                        _ready = True
                    _schreibe_cache(merged, stand)
    except Exception as e:
        print("[SmartysIPTV] EPG-Hintergrund-Fehler: %r" % (e,))
    with _lock:
        _loading = False


def _load_cache():
    """Liest die Cache-Datei in den Speicher — auch einen aelteren Stand.

    True, wenn die Datei lesbar war. Das Alter spielt hier keine Rolle: Die
    Anzeige soll sofort einen Stand haben, das Neuladen laeuft im
    Hintergrund.
    """
    global _index, _last_modified
    try:
        with open(CACHE_FILE) as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return False
        meta = data.pop(_META, None)
        alt = not isinstance(meta, dict) or meta.get("fassung") != CACHE_FASSUNG
        with _lock:
            _index = data
            # Den Server-Stand nur uebernehmen, wenn die Datei mit der
            # jetzigen Fassung eingelesen wurde.
            _last_modified = meta.get("stand") if isinstance(meta, dict) and not alt else None
        if alt:
            # Datei aus einer aelteren Fassung (anders eingelesen): als alt
            # markieren, damit der Hintergrund sie neu laedt. Sonst bliebe
            # der Stand bis zum naechsten Wechsel auf dem Server.
            try:
                os.utime(CACHE_FILE, (1, 1))
            except OSError:
                pass
        return True
    except Exception:
        return False


def clear_cache():
    """Verwirft EPG-RAM-Index und Cache-Datei, ohne die Line anzufassen."""
    global _index, _ready, _last_modified
    with _lock:
        _index = {}
        _ready = False
        _last_modified = None
    for path in (CACHE_FILE, CACHE_FILE + ".tmp"):
        try:
            os.remove(path)
        except OSError:
            pass


def ready():
    return _ready


# --------------------------------------------------------------------------
# Enigma2-eigenes EPG (DVB vom Tuner)
#
# Die Boxen haengen an Kabel oder Satellit und haben das EPG der empfangbaren
# Sender direkt im Speicher (`eEPGCache`). Das ist die bessere Quelle fuer
# alles, was ueber den Tuner laeuft: aktuell, vollstaendig, ohne Download —
# und es deckt genau die Sender ab, die im Rytec-Bestand fehlen (SAT.1,
# ORF, SRF, RTLZWEI ...).
#
# IPTV-Sender haben keine DVB-ServiceReference, deshalb wird ueber den NAMEN
# gematcht: der Anzeigename des Tuner-Senders gegen den IPTV-Namen.
# --------------------------------------------------------------------------

_ENIGMA_CACHE = {"gefragt": False, "namen": {}}


def _enigma_namen():
    """Alle Sender mit EPG aus dem Enigma2-Cache: {normalisiert: (ref, name)}.

    Wird einmal aufgebaut und behalten. Ohne Enigma2-Kontext (Testskript per
    SSH) wirft der Import — dann bleibt das Dict leer und alles laeuft wie
    bisher ueber Rytec.
    """
    if _ENIGMA_CACHE["gefragt"]:
        return _ENIGMA_CACHE["namen"]
    _ENIGMA_CACHE["gefragt"] = True
    namen = {}
    try:
        from enigma import eEPGCache, eServiceReference
        from ServiceReference import ServiceReference as SR

        cache = eEPGCache.getInstance()
        # Alle Service-Referenzen, die der EPG-Cache kennt
        refs = cache.search(("R", "I")) or []
        for ref in refs:
            try:
                text = str(ref) if not isinstance(ref, (list, tuple)) else str(ref[0])
                if not text:
                    continue
                r = eServiceReference(text)
                name = SR(r).getServiceName()
                if not name:
                    continue
                namen[normalize(name)] = text
            except Exception:
                continue
        print("[SmartysIPTV] Enigma2-EPG: %d Sender" % len(namen))
    except Exception as e:
        print("[SmartysIPTV] Enigma2-EPG nicht verfuegbar: %r" % (e,))
    _ENIGMA_CACHE["namen"] = namen
    return namen


def enigma_epg(channel_name, ab_ts=None, stunden=24):
    """Sendungen eines Senders aus dem Enigma2-EPG (Tuner).

    Liefert dieselbe Struktur wie alle_sendungen(): [(start, ende, titel)].
    Leer, wenn der Sender nicht ueber den Tuner empfangbar ist.
    """
    try:
        from enigma import eEPGCache, eServiceReference
    except Exception:
        return []

    eintraege = _enigma_namen()
    if not eintraege:
        return []
    key = normalize(channel_name)
    if not key:
        return []

    # Gleiche Stufen wie _finde(), nur auf der Enigma2-Namensliste
    treffer = eintraege.get(key)
    if not treffer:
        kompakt = key.replace(" ", "")
        for k, v in eintraege.items():
            if k.replace(" ", "") == kompakt:
                treffer = v
                break
    if not treffer:
        for k, v in eintraege.items():
            if len(k) >= 5 and (key.endswith(" " + k) or k.endswith(" " + key)):
                treffer = v
                break
    if not treffer:
        return []

    if ab_ts is None:
        ab_ts = time.time()
    bis = ab_ts + stunden * 3600
    ergebnis = []
    try:
        cache = eEPGCache.getInstance()
        events = cache.lookupService(eServiceReference(treffer)) or []
        for ev in events:
            start = ev.getBeginTime()
            ende = ev.getDuration() + start
            if ende <= ab_ts or start >= bis:
                continue
            titel = ev.getEventName() or ""
            ergebnis.append((start, ende, titel))
    except Exception:
        return []
    return ergebnis


def _finde(channel_name):
    """Passende Eintraege im Index finden — in drei Stufen.

    Die Namen passen selten zeichengenau: "DE - Das Erste HD" wird zu
    "das erste", im Cache steht aber nur "erste". "DE - SAT.1 HD" wird zu
    "sat 1", im Cache "sat1". Stufe 1 exakt, Stufe 2 ohne Leerzeichen,
    Stufe 3 Teilstring (nur ab 4 Zeichen, sonst passt "rtl" auf "rtlup").
    """
    key = normalize(channel_name)
    if not key:
        return None
    if key in _index:
        return _index[key]
    kompakt = key.replace(" ", "")
    for k, v in _index.items():
        if k.replace(" ", "") == kompakt:
            return v
    # Stufe 3 nur an Wortgrenzen: "das erste" passt auf "erste", aber
    # "rtlzwei" darf NICHT auf "rtl" passen und "een" nicht irgendwo
    # mitten in einem fremden Namen. Ein falscher Treffer ist schlimmer
    # als keiner — der Nutzer merkt es erst bei der Aufnahme.
    for k, v in _index.items():
        if len(k) < 5:
            continue
        if key.endswith(" " + k) or k.endswith(" " + key):
            return v
    return None


def zeitraum():
    """Erster und letzter Zeitstempel im Cache (oder (None, None))."""
    if not _ready or not _index:
        return None, None
    min_ts, max_ts = None, None
    for zeilen in _index.values():
        for s, e, _titel in zeilen:
            if min_ts is None or s < min_ts:
                min_ts = s
            if max_ts is None or e > max_ts:
                max_ts = e
    return min_ts, max_ts


def alle_sendungen(channel_name, ab_ts=None, stunden=12):
    """Alle bevorstehenden Sendungen eines Senders aus dem Cache.

    Fuer die EPG-Uebersicht: lookup() liefert nur jetzt/danach, hier kommt
    das ganze Zeitfenster. Ohne Netzwerk, weil der Cache beim Start gefuellt
    wird — die Uebersicht ist damit sofort da.
    """
    if not _ready or not channel_name:
        return []
    events = _finde(channel_name)
    if not events:
        return []
    if ab_ts is None:
        ab_ts = time.time()
    bis = ab_ts + stunden * 3600
    return [(s, e, titel) for s, e, titel in events
            if e > ab_ts and s < bis]


def sende_namen():
    """Alle Sender, fuer die der Cache Sendungen kennt (normalisiert)."""
    if not _ready:
        return []
    return sorted(_index.keys())


def lookup(channel_name):
    """Liefert (now_event, next_event) fuer den Kanal oder (None, None).

    Event = (start_ts, stop_ts, title).
    """
    if not _ready or not channel_name:
        return None, None
    events = _finde(channel_name)
    if not events:
        return None, None
    now = time.time()
    now_ev = None
    next_ev = None
    for start, stop, title in events:
        if start <= now < stop:
            now_ev = (start, stop, title)
        elif start > now:
            if next_ev is None or start < next_ev[0]:
                next_ev = (start, stop, title)
    return now_ev, next_ev
