# -*- coding: utf-8 -*-
"""Smartys IPTV — Sender des eigenen Empfangs (Bouquets der Box).

Die Box ist ein Receiver. Ihre eigenen Sender (Satellit, Kabel, Antenne)
stehen in Bouquets. Dieses Modul liest sie ueber Enigma2 — Namen und
Adressen kommen vom System, nicht aus einer Datei, weil der Aufbau der
Bouquet-Dateien je Image verschieden ist — und macht daraus eine
Senderquelle mit derselben Schnittstelle wie ein Anbieter. So stehen die
eigenen Sender in denselben Bildschirmen, als eigene Gruppen neben den
Gruppen des Anbieters.

Abspielen: Die Adresse eines eigenen Senders ist eine
Enigma2-Senderreferenz. Der Player uebergibt sie unveraendert an die
Wiedergabe der Box (Tuner), statt sie wie einen Netz-Strom zu behandeln.
"""

import zlib

from . import _

BOUQUET_WURZEL = ('1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "bouquets.tv" '
                  'ORDER BY bouquet')
# Kennung einer eigenen Gruppe in der Senderliste (vor dem Bouquet-Namen).
VORSILBE = "dvb:"
# Einstellungen: Liste der gewaehlten Bouquets und der nicht gewaehlten Sender.
SCHLUESSEL = "dvb_bouquets"
AUSGESCHLOSSEN = "dvb_aus"


def ist_ref(text):
    """True fuer die Adresse eines Senders des Empfaengers.

    Eine Netz-Adresse traegt ein Schema (http://, rtmp:// ...). Eine
    Senderreferenz besteht aus Zahlen und Schluesseln zwischen zehn
    Doppelpunkten und hat kein Schema.
    """
    if not isinstance(text, str) or "://" in text or not text.startswith("1:"):
        return False
    teile = text.split(":")
    if len(teile) != 11 or not teile[3]:
        return False
    return teile[1].isdigit() and teile[2].isdigit()


def kennung(ref):
    """Eine feste, positive Nummer fuer eine Adresse (fuer Favoriten und
    Wiedergabe, wie bei einem Anbieter)."""
    n = zlib.crc32(ref.encode("utf-8")) & 0x7FFFFFFF
    return n or 1


def _handler():
    from enigma import eServiceCenter
    return eServiceCenter.getInstance()


def _referenz(text):
    from enigma import eServiceReference
    return eServiceReference(text)


def _name(ref):
    """Anzeigename einer Referenz, so wie ihn die Box selbst fuehrt."""
    try:
        from ServiceReference import ServiceReference
        name = (ServiceReference(ref).getServiceName() or "").strip()
        if name:
            return name
    except Exception:
        pass
    try:
        name = (_handler().info(ref).getName(ref) or "").strip()
        if name:
            return name
    except Exception:
        pass
    try:
        return (ref.getName() or "").strip()
    except Exception:
        return ""


# Ordner, in dem die Box ihre Bouquet-Dateien fuehrt (fuer den Notweg).
ORDNER = "/etc/enigma2"


def _sender_aus_datei(bouquet_ref):
    """Notweg, falls Enigma2 die Liste eines Bouquets nicht herausrueckt:
    die Senderdatei des Bouquets lesen. Ihr Aufbau ist ueblich: eine Zeile
    '#SERVICE <Adresse>' je Sender. Die Namen kommen weiter von der Box;
    fehlt einer, steht die Kennung des Senders da.
    """
    import os
    import re
    key = bouquet_ref.split('"')[1] if '"' in bouquet_ref else ""
    if not re.match(r"^[\w.\-]+$", key or ""):
        return []
    try:
        with open(os.path.join(ORDNER, key), encoding="utf-8",
                  errors="replace") as f:
            zeilen = f.readlines()
    except OSError:
        return []
    erg = []
    for z in zeilen:
        z = z.strip()
        if not z.startswith("#SERVICE "):
            continue
        ref = z[len("#SERVICE "):].strip()
        if ist_ref(ref):
            erg.append({"ref": ref, "name": ""})
    for s in erg:
        name = ""
        try:
            name = _name(_referenz(s["ref"]))
        except Exception:
            name = ""
        s["name"] = name or "Sender " + s["ref"].split(":")[3]
    return erg


def _liste(ref, handler):
    """Die Eintraege einer Enigma2-Liste bis zu deren Ende."""
    erg = []
    try:
        liste = handler.list(ref)
    except Exception:
        return erg
    while True:
        try:
            n = liste.getNext()
        except Exception:
            break
        if n is None or not n.valid():
            break
        erg.append(n)
    return erg


def bouquets(handler=None):
    """Die TV-Bouquets der Box in ihrer Reihenfolge.

    Jeder Eintrag: {"key", "name", "ref"} — key ist der Dateiname des
    Bouquets und bleibt, solange das Bouquet besteht; ref ist seine
    Adresse fuer das Lesen der Sender.
    """
    erg = []
    try:
        if handler is None:
            handler = _handler()
        for ref in _liste(_referenz(BOUQUET_WURZEL), handler):
            text = ref.toString()
            key = text.split('"')[1] if '"' in text else text
            name = _name(ref) or key
            if not key or key in [b["key"] for b in erg]:
                continue
            erg.append({"key": key, "name": name, "ref": text})
    except Exception:
        return erg
    return erg


def sender(bouquet_ref, handler=None):
    """Die Sender eines Bouquets in seiner Reihenfolge: [{"name", "ref"}].

    Markierungen und Unterlisten eines Bouquets zaehlen nicht als Sender.
    """
    erg = []
    try:
        if handler is None:
            handler = _handler()
        for ref in _liste(_referenz(bouquet_ref), handler):
            text = ref.toString()
            if ("FROM BOUQUET" in text or text.startswith("1:64:")
                    or text.startswith("1:7:")):
                continue
            name = _name(ref)
            if not name or name.startswith("= "):
                continue
            erg.append({"name": name, "ref": text})
    except Exception:
        erg = []
    if not erg:
        try:
            erg = _sender_aus_datei(bouquet_ref)
        except Exception:
            erg = []
    return erg


def auswahl(cfg):
    """(Schluessel der gewaehlten Bouquets, Adressen der nicht gewaehlten Sender)."""
    try:
        gewaehlt = [str(k) for k in (cfg.get(SCHLUESSEL, []) or [])]
    except Exception:
        gewaehlt = []
    try:
        aus = set(str(r) for r in (cfg.get(AUSGESCHLOSSEN, []) or []))
    except Exception:
        aus = set()
    return gewaehlt, aus


def aktiv(cfg):
    """True, sobald mindestens ein Bouquet des Empfaengers gewaehlt ist."""
    try:
        return bool(auswahl(cfg)[0])
    except Exception:
        return False


def programm(ref, minuten=240):
    """Das Programm einer Senderreferenz aus dem Programmspeicher der Box:
    [(beginn, ende, titel), ...]. Die Reihenfolge der Werte folgt den
    Abfragebuchstaben: B Beginn, D Dauer, T Titel.
    """
    erg = []
    try:
        from enigma import eEPGCache
        zeilen = eEPGCache.getInstance().lookupEvent(
            ["BDT", (ref, -1, -1, int(minuten))]) or []
    except Exception:
        return erg
    for z in zeilen:
        try:
            beginn = int(z[0])
            dauer = int(z[1])
            titel = z[2]
        except Exception:
            continue
        if titel:
            erg.append((beginn, beginn + dauer, titel))
    return erg


def jetzt_danach(ref):
    """(laufende Sendung, naechste Sendung) als (beginn, ende, titel) —
    ein Teil darf None sein, wenn dafuer kein Eintrag vorliegt."""
    import time
    jetzt = int(time.time())
    eintraege = programm(ref)
    laufend = None
    naechste = None
    for n, (beginn, ende, _t) in enumerate(eintraege):
        if beginn <= jetzt < ende:
            laufend = eintraege[n]
            naechste = eintraege[n + 1] if n + 1 < len(eintraege) else None
            break
    if laufend is None:
        for beginn, ende, _t in eintraege:
            if beginn >= jetzt:
                naechste = (beginn, ende, _t)
                break
    return laufend, naechste


# Programm nach Sendernamen: Karte Name -> Adresse aller TV-Sender der Box.
_namen_karte = None
_QLITAET = ("hd", "fhd", "uhd", "sd", "4k")


def _normiert(name):
    return " ".join(str(name or "").casefold().replace(",", " ").replace(".", " ").split())


def _ohne_qlitaet(name):
    teile = [t for t in _normiert(name).split() if t not in _QLITAET]
    return " ".join(teile)


def _namen_aufbauen():
    """Sucht fuer alle TV-Sender der Box (aller Bouquets) ihre Adresse unter
    ihrem Namen. Ein Name, der zu mehreren verschiedenen Sendern gehoert,
    bleibt weg — ein falscher Treffer ist schlimmer als keiner."""
    karte = {}
    mehrfach = set()
    for b in bouquets():
        for s in sender(b["ref"]):
            if not s["name"] or s["name"].startswith("Sender ") and s["ref"].split(":")[3] in s["name"]:
                continue
            for schluss in (_normiert(s["name"]), _ohne_qlitaet(s["name"])):
                if not schluss:
                    continue
                if schluss in karte and karte[schluss] != s["ref"]:
                    mehrfach.add(schluss)
                else:
                    karte[schluss] = s["ref"]
    for schluss in mehrfach:
        karte.pop(schluss, None)
    return karte


def ref_fuer_name(name):
    """Adresse des Senders der Box mit diesem Namen (ohne Rücksicht auf
    „HD“, „UHD“ und ähnliche Zusätze) oder None."""
    global _namen_karte
    try:
        if _namen_karte is None:
            _namen_karte = _namen_aufbauen()
        karte = _namen_karte
        return karte.get(_normiert(name)) or karte.get(_ohne_qlitaet(name)) or None
    except Exception:
        return None


def programm_fuer_name(name):
    """(laufende Sendung, naechste Sendung) aus dem Programmspeicher der Box
    fuer einen Sendernamen — None, wenn die Box dazu keinen Sender kennt oder
    kein Programm hat. So bekommt auch ein Sender aus einer Anbieter-Line das
    Programm des eigenen Empfangs."""
    ref = ref_fuer_name(name)
    if not ref:
        return None
    try:
        laufend, naechste = jetzt_danach(ref)
    except Exception:
        return None
    if laufend is None and naechste is None:
        return None
    return laufend, naechste


class _Konto:
    """Traegt die Adressen der eigenen Sender und reicht sie unter der
    Nummer des Senders heraus (so fragt die Senderliste jede Quelle ab)."""

    def __init__(self, quelle):
        self.quelle = quelle
        self.user = _("Empfänger")

    def stream_url(self, stream_id, ext="ts"):
        return self.quelle.dvb_ref(stream_id)

    def __getattr__(self, name):
        # Alles, was nur der Anbieter kann (Filme, Serien), holt der eigene
        # Empfang von der bisherigen Quelle. Fehlt diese Weiterreichung,
        # endet der Klick auf eine Serien-Folge in einem Attributfehler und
        # die Box stuerzt ab (`_Konto` hat kein `series_url`).
        if name.startswith("__"):
            raise AttributeError(name)
        quelle = self.__dict__.get("quelle")
        basis = getattr(quelle, "basis", None)
        creds = getattr(basis, "creds", None)
        if creds is not None:
            return getattr(creds, name)
        raise AttributeError(name)


class Empfaenger:
    """Senderquelle fuer den eigenen Empfang — mit der Schnittstelle einer
    Anbieter-Quelle, damit dieselben Bildschirme sie anzeigen koennen.

    basis: die bisherige Quelle (Anbieter oder eigene Wiedergabeliste) oder
    None. Alles, was hier nicht selbst definiert ist (Filme, Serien,
    Suche), geht an sie.
    """

    def __init__(self, cfg, basis=None):
        self.cfg = cfg
        self.basis = basis
        self.creds = _Konto(self)
        self._adressen = {}   # Nummer -> Adresse
        self._zahlen = {}    # Adresse -> Nummer

    def dvb_ref(self, stream_id):
        try:
            return self._adressen.get(int(stream_id), "")
        except Exception:
            return ""

    def _diagnose(self, text):
        """Notiert, warum ein Bouquet keine Sender lieferte: was die Box fuer
        jedes gewaehlte Bouquet roh herausgibt (Zahl, erster Eintrag, Name)."""
        try:
            from . import diag
            handler = _handler()
            gewaehlt = [k for k in auswahl(self.cfg)[0]]
            bericht = []
            for b in bouquets():
                if b["key"] not in gewaehlt:
                    continue
                roh = _liste(_referenz(b["ref"]), handler)
                erstes = roh[0] if roh else None
                bericht.append((
                    b["name"], len(roh),
                    (erstes.toString()[:48] if erstes else None,
                     getattr(erstes, "flags", None) if erstes else None,
                     _name(erstes)[:24] if erstes else None)))
            diag.log("dvb.live_streams: keine Sender fuer %s | gewaehlt: %s | roh: %s"
                     % (text, gewaehlt, bericht))
        except Exception as e:
            try:
                from . import diag
                diag.log("dvb._diagnose: %r" % (e,))
            except Exception:
                pass

    def _sender(self):
        """Die gewaehlten Sender je Bouquet in dessen Reihenfolge.

        Jeder Sender steht in jedem gewaehlten Bouquet, in dem ihn die Box
        fuehrt — ein Bouquet ist eine Liste der Box, kein Ausschnitt von
        „Alle“. Nur innerhalb eines Bouquets zaehlt jede Adresse einmal.
        """
        gewaehlt, aus = auswahl(self.cfg)
        erg = []
        for b in bouquets():
            if b["key"] not in gewaehlt:
                continue
            gesehen = set()
            for s in sender(b["ref"]):
                ref = s["ref"]
                if ref in aus or ref in gesehen:
                    continue
                gesehen.add(ref)
                sid = self._zahlen.get(ref) or kennung(ref)
                self._zahlen[ref] = sid
                self._adressen[sid] = ref
                erg.append({
                    "stream_id": sid,
                    "name": s["name"],
                    "stream_icon": "",
                    "epg_name": s["name"],
                    "category_id": VORSILBE + b["key"],
                    "dvb_ref": ref,
                })
        return erg

    def live_categories(self):
        """Die gewaehlten Bouquets als eigene Gruppen, dann die des Anbieters.

        Die eigenen Gruppen sind auf der Box zu Hause und duerfen nie daran
        haengen, ob der Anbieter gerade erreichbar ist. Ist er es nicht, kommt
        seine letzte gute Liste dazu (der Notbehalt, den die Anzeige sonst
        selbst einschlaegt), gibt es die nicht, bleiben die eigenen Gruppen
        trotzdem stehen.
        """
        gewaehlt, _aus = auswahl(self.cfg)
        erg = [{"category_id": VORSILBE + b["key"], "category_name": b["name"]}
               for b in bouquets() if b["key"] in gewaehlt]
        if self.basis is None:
            return erg
        try:
            erg.extend(self.basis.live_categories() or [])
        except Exception as e:
            letzte = None
            try:
                letzte = self.basis.list_cache_get("live_categories")
            except Exception:
                letzte = None
            if letzte:
                erg.extend(letzte)
            else:
                from . import diag
                diag.log("dvb.live_categories: Anbieter nicht erreichbar (%s) — nur eigene Gruppen" % (e,))
        return erg

    def _logos(self, eintraege):
        """Sender der eigenen Bouquets bekommen nur das Logo, das der Receiver
        selbst fuer sie bereithaelt (Picon-Datei). Es wird nichts aus dem
        Netz geladen: Die eigenen Bouquets sollen keinen Datenverkehr
        erzeugen. Findet sich kein Picon, bleibt das Feld leer."""
        if not eintraege:
            return
        try:
            from . import picon
        except Exception:
            return
        for s in eintraege:
            if s.get("stream_icon") or not s.get("dvb_ref"):
                continue
            try:
                pfad = picon.lokales_logo(s["dvb_ref"], s.get("name"))
            except Exception:
                pfad = None
            if pfad:
                s["stream_icon"] = pfad

    def live_streams(self, category_id=None):
        text = "" if category_id is None else str(category_id)
        if text and not text.startswith(VORSILBE):
            # Eine Gruppe des Anbieters: dort nachfragen.
            return self.basis.live_streams(category_id) if self.basis is not None else []
        eigene = self._sender()
        self._logos(eigene)
        if text.startswith(VORSILBE):
            erg = [s for s in eigene if s["category_id"] == text]
            if not erg:
                self._diagnose(text)
            return erg
        # "Alle": eigene Sender, dann die des Anbieters. In "Alle" steht jede
        # Adresse nur einmal (im ersten Bouquet der Box, das sie fuehrt).
        einmal = []
        gesehen = set()
        for s in eigene:
            if s["dvb_ref"] in gesehen:
                continue
            gesehen.add(s["dvb_ref"])
            einmal.append(s)
        if self.basis is not None:
            try:
                return einmal + (self.basis.live_streams(None) or [])
            except Exception:
                return einmal
        return einmal

    def short_epg(self, stream_id, limit=2):
        """Jetzt/Danach aus dem Programmspeicher der Box."""
        ref = self.dvb_ref(stream_id)
        if ref:
            teile = programm(ref)[:max(1, int(limit or 2))]
            return {"epg_listings": [
                {"title": t, "start_timestamp": str(a), "stop_timestamp": str(e)}
                for a, e, t in teile]}
        if self.basis is not None:
            return self.basis.short_epg(stream_id, limit=limit)
        return {}

    def nachbar(self, stream_id, vorwaerts):
        """Den naechst- oder vorausgehenden Sender in derselben Gruppe."""
        ref = self.dvb_ref(stream_id)
        if not ref:
            return None
        for gruppe in self.live_categories():
            if not str(gruppe.get("category_id", "")).startswith(VORSILBE):
                continue
            zeilen = self.live_streams(gruppe["category_id"])
            for n, s in enumerate(zeilen):
                if s["dvb_ref"] == ref:
                    if vorwaerts:
                        return zeilen[n + 1] if n + 1 < len(zeilen) else None
                    return zeilen[n - 1] if n > 0 else None
        return None

    def list_cache_put(self, *a, **_k):
        # Der Zwischenspeicher gehoert dem Anbieter (letzte gute Listen).
        try:
            return self.basis.list_cache_put(*a) if self.basis is not None else None
        except Exception:
            return None

    def list_cache_get(self, *a, **_k):
        try:
            return self.basis.list_cache_get(*a) if self.basis is not None else None
        except Exception:
            return None

    def _list_cache_all(self):
        return self.basis._list_cache_all() if self.basis is not None else {}

    def auth(self):
        from .api import ApiError
        raise ApiError(_("Sender des Empfängers haben kein Anbieter-Konto"))

    def __getattr__(self, name):
        # Alles Uebrige (Filme, Serien, Suche ...) geht an die bisherige Quelle.
        if name.startswith("__"):
            raise AttributeError(name)
        if self.basis is not None:
            return getattr(self.basis, name)
        raise AttributeError(name)


def umhuellen(cfg, basis):
    """Die Senderquelle fuer die Bildschirme: bei gewaehlten Bouquets die
    Quelle des eigenen Empfangs (mit der bisherigen Quelle darin), sonst
    die bisherige Quelle unveraendert."""
    try:
        if aktiv(cfg):
            return Empfaenger(cfg, basis)
    except Exception:
        pass
    return basis
