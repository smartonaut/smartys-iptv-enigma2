# -*- coding: utf-8 -*-
"""Smartys IPTV — Live-TV-Kanalliste (Kategorie-Filter, Aufnahme, Vorschau, EPG, Picon)."""

import base64
import re
import time

from Screens.MessageBox import MessageBox
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.ProgressBar import ProgressBar
from Tools.LoadPixmap import LoadPixmap
from enigma import eTimer

from . import _
from .screens_base import BaseListScreen
from . import player as vlc_player
from . import recorder
from . import picon
from . import theme
from . import previewfit

# Fuehrende Nummerierung in Sendernamen: "1. ", "01 - ", "1) ", "1: ".
# Nicht "RTL2" oder "3sat" — dort steht die Ziffer mitten im Namen.
_LEADING_NUM = re.compile(r"^\s*\d{1,3}\s*[\.\)\-\:]?\s+")


def _b64(s):
    try:
        return base64.b64decode(s, validate=True).decode("utf-8", "replace")
    except Exception:
        return s or ""


def _fmt_time(s):
    if not s:
        return ""
    s = s.strip()
    if len(s) >= 16:
        try:
            return s[11:16]
        except Exception:
            pass
    return s


def _uhr(zeitstempel):
    """Sekunden seit 1970 als HH:MM (leer bei 0)."""
    try:
        st = time.localtime(int(zeitstempel))
        return "%02d:%02d" % (st.tm_hour, st.tm_min)
    except Exception:
        return ""


def _zahl(wert):
    """Zeitstempel aus der EPG-Antwort als Zahl (0, wenn unbrauchbar)."""
    try:
        return int(float(wert or 0))
    except Exception:
        return 0


class LiveListScreen(BaseListScreen):
    screen_name = "SmartysLiveList"
    header_text = _("Live-TV")
    subtitle_text = _("Sender wählen")
    preview = True
    epg = True
    picon = True
    from . import theme as _theme
    tasten = [
        (_theme.TASTE_OK, "OK", _("Abspielen")),
        (_theme.TASTE_ROT, "ROT", _("Aufnahme")),
        (_theme.TASTE_GELB, "GELB", _("Favorit")),
        (_theme.TASTE_BLAU, "BLAU", _("Sortierung")),
        (None, "EXIT", _("Zurück")),
    ]

    # Sortiermodi in der Reihenfolge, in der BLAU sie durchschaltet.
    # "original" ist die Reihenfolge des Anbieters — die hat oft System
    # (HD vor SD, nach Region), deshalb bleibt sie der erste Zustand.
    SORT_MODES = ("original", "az", "za", "fav_first")
    SORT_LABEL = {
        "original": _("Anbieter"),
        "az": "A-Z",
        "za": "Z-A",
        "fav_first": _("Favoriten zuerst"),
    }

    def __init__(self, session, cfg, category_id=None,
                 header_text=None, subtitle_text=None):
        # Vorschau (PIP) aus den Einstellungen lesen, bevor der Skin gebaut wird.
        try:
            from .config import Config
            self.preview = bool(Config().load().get("preview", True))
        except Exception:
            self.preview = True
        # "__fav__" ist kein echtes Kategorie-ID, sondern der Wunsch nach
        # einer reinen Favoritenliste (kommt aus categories.py).
        self.favorites_only = (category_id == "__fav__")
        if self.favorites_only:
            category_id = None
        super().__init__(session, cfg, category_id, header_text, subtitle_text)

        self["epg"] = Label()
        self["picon"] = Pixmap()

        # Uhrzeit oben rechts über dem Vorschaufenster (nur mit Vorschau).
        self._uhr_timer = eTimer()
        try:
            self._uhr_timer.callback.append(self._uhr_aktualisieren)
        except Exception:
            self._uhr_timer.timeout.connect(self._uhr_aktualisieren)
        if 'name="uhr"' in (self.skin or ""):
            self["uhr"] = Label()
            self._uhr_aktualisieren()
            self._uhr_timer.start(10000)
        # Unter dem Vorschaufenster: Danach-Zeile und Laufzeitbalken
        # der laufenden Sendung (siehe theme.build_skin).
        self._epg_karte = 'name="epg_next"' in (self.skin or "")
        if self._epg_karte:
            self["epg_next"] = Label()
            self["epg_progress"] = ProgressBar()
        self._epg_start = 0
        self._epg_stop = 0
        self._epg_balken_timer = eTimer()
        try:
            self._epg_balken_timer.callback.append(self._epg_balken)
        except Exception:
            self._epg_balken_timer.timeout.connect(self._epg_balken)

        # 0.5.42: Das Vorschaufenster richtet sich nach dem Massstab, in dem
        # die Box das Menue wirklich zeigt (siehe previewfit.py) — beim ersten
        # Einblenden und jedes Mal, wenn der Bildschirm wieder sichtbar wird.
        if self.preview:
            self.onShow.append(lambda: previewfit.starte(self, 1200))

        # Debounce-Timer: Vorschau erst nach kurzem Verharren auf einem Sender.
        self._preview_timer = eTimer()
        try:
            self._preview_timer.callback.append(self._preview_tick)
        except Exception:
            self._preview_timer.timeout.connect(self._preview_tick)

        # EPG-Timer (etwas schneller als die Vorschau).
        self._epg_timer = eTimer()
        try:
            self._epg_timer.callback.append(self._update_epg)
        except Exception:
            self._epg_timer.timeout.connect(self._update_epg)

        # Picon-Timer: Logo des markierten Senders aktualisieren.
        self._picon_timer = eTimer()
        try:
            self._picon_timer.callback.append(self._update_picon)
        except Exception:
            self._picon_timer.timeout.connect(self._update_picon)

        # Logo-Nachsetz-Timer: Kommt das Logo erst im Hintergrund an, wird
        # es hier nachgesetzt (sonst bliebe das Logo des vorigen Senders stehen).
        self._logo_timer = eTimer()
        try:
            self._logo_timer.callback.append(self._logo_nachsehen)
        except Exception:
            self._logo_timer.timeout.connect(self._logo_nachsehen)
        self._logo_sid = None
        self._logo_versuche = 0
        self._logo_groesse = None

        self["list"].onSelectionChanged.append(self._on_selection_changed)
        # Beim Verlassen der Liste: Vorschau stoppen (läuft sonst im
        # Hintergrund weiter) und Debounce-Timer abmelden (die würden
        # nach dem Close auf zerstörte Widgets zugreifen).
        self._preview_started = False
        self.onClose.append(self._on_close)

    def on_yellow(self):
        """GELB: markierten Sender als Favorit merken oder entfernen."""
        sel = self["list"].getCurrent()
        if not sel or not sel[1]:
            return
        sid = sel[1].get("stream_id")
        if sid is None:
            return
        neu = self.cfg.toggle_favorite(sid)
        name = sel[1].get("name", "?")
        self["status"].setText(
            _("%s ist jetzt Favorit") % name if neu
            else _("%s ist kein Favorit mehr") % name)
        # Liste neu aufbauen, damit das Sternchen sofort erscheint.
        self._reload()

    def on_blue(self):
        """BLAU: Sortierung durchschalten (Anbieter -> A-Z -> Z-A -> Favoriten)."""
        aktuell = self.cfg.get("sort_mode", "original")
        try:
            idx = self.SORT_MODES.index(aktuell)
        except ValueError:
            idx = 0
        neu = self.SORT_MODES[(idx + 1) % len(self.SORT_MODES)]
        self.cfg.set("sort_mode", neu)
        try:
            self.cfg.save()
        except Exception:
            pass
        # Markierung merken, damit man nach dem Umsortieren nicht wieder
        # oben in der Liste landet und den Sender suchen muss.
        sel = self["list"].getCurrent()
        merken = sel[1].get("stream_id") if sel and sel[1] else None
        self._reload()
        self["status"].setText(
            _("Sortierung: %s") % self.SORT_LABEL.get(neu, neu))
        self._springe_zu(merken)

    def _springe_zu(self, stream_id):
        """Cursor auf den zuvor markierten Sender setzen (nach Sortierung)."""
        if stream_id is None:
            return
        try:
            eintraege = self["list"].list or []
        except Exception:
            return
        for i, eintrag in enumerate(eintraege):
            daten = eintrag[1] if isinstance(eintrag, (tuple, list)) and len(eintrag) > 1 else None
            if isinstance(daten, dict) and daten.get("stream_id") == stream_id:
                try:
                    self["list"].moveToIndex(i)
                except Exception:
                    pass
                return

    def _reload(self):
        try:
            items, status = self._fetch()
        except Exception:
            return
        self["list"].setList(items)
        self["status"].setText(status)

    def _on_close(self):
        self._closed = True
        # Bildschirm zu: keine ausstehende Ausrichtung des Vorschaufensters
        # mehr (das Video ist wieder im Vollbild).
        try:
            previewfit.stoppe()
        except Exception:
            pass
        for t in (self._preview_timer, self._epg_timer, self._picon_timer,
                  self._logo_timer, getattr(self, "_open_timer", None)):
            try:
                t.stop()
            except Exception:
                pass
        try:
            self._epg_poll_timer.stop()
        except Exception:
            pass
        try:
            self._epg_balken_timer.stop()
        except Exception:
            pass
        try:
            self._uhr_timer.stop()
        except Exception:
            pass
        try:
            self._epg_cache_timer.stop()
        except Exception:
            pass
        if self._preview_started:
            try:
                self.session.nav.stopService()
            except Exception:
                pass

    def _fetch(self):
        # 0.5.19: Live-Laden mit Last-Good-Fallback (pro Kategorie).
        err = None
        streams = None
        try:
            streams = self.api.live_streams(self.category_id)
        except Exception as e:
            from . import diag
            diag.log("channellist._fetch: %s" % e)
            err = str(e)
        if err is None and isinstance(streams, list) and streams:
            self.api.list_cache_put("live_streams", streams, self.category_id)
        else:
            streams = self.api.list_cache_get("live_streams", self.category_id)
            if streams:
                self["status"].setText(
                    _("Backend blockt — Senderliste aus lokalem Speicher (%s)")
                    % self.api._list_cache_all().get(self.api.creds.user, {}).get(
                        "saved_at", "?"))
            else:
                # 0.5.42: Ein Bouquet des Empfaengers ohne Sender ist kein
                # Fehler der Anbieter-Line — klar benennen.
                from . import dvb
                if str(self.category_id or "").startswith(dvb.VORSILBE):
                    self["list"].setList(
                        [(_("Keine Sender in diesem Bouquet gefunden"), None)])
                    return ([], _("Keine Sender"))
                self["list"].setList([(
                    _("Fehler: %s") % (err or _("unerwartete Daten der Line")), None)])
                # 0.5.23: CRITICAL FIX fuer "cannot unpack non-iterable":
                # Diese Methode MUSS IMMER ein Tupel zurueckgeben, da der
                # Aufrufer (_reload) `items, status = self._fetch()`
                # destrukturiert. Ein blankes `return` (None) ruinierte es.
                return ([], _("Fehler beim Laden"))
        # Manche Panels liefern Kategorie-Trenner als Pseudo-Sender mit
        # ("##### BELGIUM HD #####"). Sie haben keinen spielbaren Stream und
        # stehen als erste Zeile in der Liste — dann bleibt die Vorschau
        # schwarz und das Logo leer. Also rausfiltern.
        echte = []
        for s in streams:
            name = (s.get("name") or "").strip()
            if not name or name.startswith("#####") or name.startswith("----"):
                continue
            try:
                if int(s.get("stream_id") or 0) <= 0:
                    continue
            except Exception:
                continue
            echte.append(s)
        favs = self.cfg.favorites()
        if self.favorites_only:
            # Auf "echte" filtern, nicht auf "streams": daraus wird die Liste
            # gebaut, ein Filter auf streams haette keine Wirkung.
            favs_set = set(favs)
            echte = [s for s in echte
                     if str(s.get("stream_id")) in favs_set]

        eintraege = []
        for s in echte:
            name = s.get("name", "?")
            from .epgbackup import clean_display_title
            name = clean_display_title(name)
            if str(s.get("stream_id")) in favs:
                # Kein Emoji: die Box rendert sie als leeres Kaestchen.
                name = "* " + name
            eintraege.append((name, s))

        # Sortierung anwenden. Der Vergleich läuft auf dem Sendernamen ohne
        # das Favoriten-Sternchen und ohne führende Zahlen, sonst sortiert
        # "1. Das Erste" vor "ARD" obwohl der Nutzer alphabetisch meint.
        modus = self.cfg.get("sort_mode", "original")
        if modus in ("az", "za", "fav_first"):
            eintraege = self._sortiere(eintraege, modus, favs)

        return (eintraege, _("%d Sender") % len(echte))

    def _sortiere(self, eintraege, modus, favs):
        """Sortiert die Liste nach dem gewählten Modus."""
        def schluessel(eintrag):
            daten = eintrag[1] if isinstance(eintrag, (tuple, list)) else eintrag
            name = (daten.get("name") or "").strip()
            # Favoriten-Sternchen abschneiden, sonst stehen alle Favoriten
            # gemeinsam unter "*" am Anfang.
            if name.startswith("* "):
                name = name[2:]
            # Umlaute wie im Deutschen einordnen: ohne das landet "Ärzte"
            # hinter "ZDF", weil casefold() nach Unicode-Codepoint sortiert.
            name = name.casefold()
            for a, b in (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")):
                name = name.replace(a, b)
            # Fuehrende Nummerierung entfernen: sonst steht "1. Das Erste"
            # vor "ARD", obwohl alphabetisch gemeint ist. Betrifft "1. X",
            # "01 - X", "1) X", "1: X" - aber nicht "RTL2" oder "3sat",
            # weil dort die Ziffern mitten im Namen stehen.
            name = _LEADING_NUM.sub("", name).strip()
            return name

        if modus == "az":
            return sorted(eintraege, key=schluessel)
        if modus == "za":
            return sorted(eintraege, key=schluessel, reverse=True)
        # fav_first: Favoriten nach oben, innerhalb der Gruppen alphabetisch
        fav_set = set(favs)

        def fav_schluessel(eintrag):
            daten = eintrag[1] if isinstance(eintrag, (tuple, list)) else eintrag
            ist_fav = str(daten.get("stream_id")) in fav_set
            return (0 if ist_fav else 1, schluessel(eintrag))

        return sorted(eintraege, key=fav_schluessel)

    def _on_select(self, ch):
        stream_id = ch.get("stream_id")
        name = ch.get("name", "")
        stream_icon = ch.get("stream_icon", "")
        url = self.api.creds.stream_url(stream_id, "ts")
        recorder.confirm_if_recording(
            self.session,
            lambda: self._open_player(url, name, stream_id, stream_icon))

    def _open_player(self, url, name="", stream_id=None, stream_icon=None):
        """Vollbild: StreamPlayer-Screen öffnen (rendert das Video + EPG)."""
        from .epgbackup import clean_display_title
        sauberer_name = clean_display_title(name)
        # 0.5.30/0.5.31: Vor dem Vollbild-Open den Vorschau-Service sauber
        # stoppen. Die Vorschau haelt den Kernel-Decoder (VIDEO_FREEZE im
        # Kernel-Log) — ohne Reset bleibt das Bild als Standbild haengen.
        try:
            self._preview_timer.stop()
        except Exception:
            pass
        if self._preview_started:
            try:
                self.session.nav.stopService()
            except Exception:
                pass
            self._preview_started = False
        # 0.5.31: Decoder-Reset: playService(None) schaltet den Service
        # komplett ab, so dass der nächste playService-Call den Kernel-Decoder
        # neu anwirft (VIDEO_PLAY im Kernel-Log) statt FREEZE zu behalten.
        try:
            from enigma import eServiceReference
            self.session.nav.playService(eServiceReference())
        except Exception:
            pass

        def _open():
            try:
                vlc_player.open_player(self.session, url, name=sauberer_name,
                                       stream_id=stream_id, api=self.api,
                                       stream_icon=stream_icon)
            except Exception:
                pass

        try:
            from enigma import eTimer
            self._open_timer = eTimer()
            self._open_timer.callback.append(_open)
            self._open_timer.start(600, True)
        except Exception:
            _open()

    def _on_selection_changed(self):
        # Vorschau + EPG + Picon verzögert starten.
        self._preview_timer.start(600, True)
        self._epg_timer.start(300, True)
        self._picon_timer.start(150, True)

    def _current_stream(self):
        sel = self["list"].getCurrent()
        if not sel or not sel[1]:
            return None
        return sel[1]

    def _preview_tick(self):
        """Spielt den markierten Sender im Pig-Fenster ab (Live-Vorschau)."""
        ch = self._current_stream()
        if not ch:
            return
        url = self.api.creds.stream_url(ch.get("stream_id"), "ts")
        # GStreamer (4097) fuer das Vorschaufenster: exteplayer3 uebernimmt
        # den Decoder im Vollbild und rendert nicht in ein Pig.
        if vlc_player.play_service(
                self.session, url, servicetype=vlc_player.SERVICE_EXTPLAYER3):
            self._preview_started = True
            # Nach dem Umschalten setzt Enigma2 das Fenster neu: ausrichten.
            previewfit.starte(self, 700)

    def _uhr_aktualisieren(self):
        """Uhrzeit oben rechts über dem Vorschaufenster (Timer-Aufruf, darf
        nie eine Ausnahme auslösen)."""
        try:
            self["uhr"].setText(time.strftime("%H:%M"))
        except Exception:
            pass

    def _update_picon(self):
        """Lädt/zeigt das Senderlogo des markierten Senders (eingepasst in
        seinen Kasten, damit es nicht unter die Schrift reicht)."""
        ch = self._current_stream()
        if not ch:
            return
        sid = str(ch.get("stream_id", ""))
        if sid != self._logo_sid:
            self._logo_sid = sid
            self._logo_versuche = 0
        if self._logo_groesse is None:
            self._logo_groesse = theme.logo_groesse(theme.LISTE_LOGO_KASTEN)
        self._setze_logo(ch.get("stream_icon", ""), sid)

    def _setze_logo(self, icon_url, sid):
        """Setzt das Logo des markierten Senders; kommt es erst im Hintergrund
        an, sieht der Nachsetz-Timer nach kurzer Zeit erneut nach."""
        # Timer-Aufruf: darf nie eine Ausnahme auslösen (sonst stürzt Enigma2 ab).
        try:
            pfad = picon.anzeige_datei(icon_url, sid, self._logo_groesse)
            if pfad:
                pix = LoadPixmap(pfad)
                if pix:
                    self["picon"].instance.setPixmap(pix)
                    self["picon"].show()
                    return
            # Noch nicht da: das Logo des vorigen Senders nicht stehen lassen.
            self["picon"].hide()
            self._logo_versuche = getattr(self, "_logo_versuche", 0) + 1
            if self._logo_versuche < 30:
                self._logo_timer.start(400, True)
        except Exception:
            pass

    def _logo_nachsehen(self):
        """Nachsetzen, aber nur für den Sender, der noch markiert ist."""
        try:
            if getattr(self, "_closed", False):
                return
            ch = self._current_stream()
            if not ch:
                return
            sid = str(ch.get("stream_id", ""))
            if sid == getattr(self, "_logo_sid", None):
                self._setze_logo(ch.get("stream_icon", ""), sid)
        except Exception:
            pass

    def _update_epg(self):
        """Lädt short_epg asynchron (Thread) und zeigt 'Jetzt / Danach' unter der Liste."""
        # 0.5.32: Falls der Panel-EPG-Cache veraltet ist, im Hintergrund
        # frisch laden (Vollbild-/Aufnahme-EPG nutzt epgbackup). Lock-gesichert,
        # kostet nur os.stat je Timer-Tick.
        try:
            from .epgbackup import refresh_if_stale
            refresh_if_stale()
        except Exception:
            pass
        ch = self._current_stream()
        if not ch:
            self._epg_anzeigen("")
            return
        stream_id = ch.get("stream_id")
        # 0.5.39: sofort aus dem Cache der Box zeigen (ohne Netz). Die Anbieter-
        # Line fragt nur noch an, wenn der eigene Server den Sender nicht kennt.
        self._epg_cache_takt()
        if self._epg_aus_cache():
            return
        # Token: eine veraltete Antwort (Nutzer ist weitergescrollt) darf nicht
        # über einem anderen Sender landen.
        self._epg_token = getattr(self, "_epg_token", 0) + 1
        token = self._epg_token
        self._epg_sid = stream_id
        self._epg_antworten = {}

        def _fetch():
            try:
                data = self.api.short_epg(stream_id, limit=2)
            except Exception:
                data = None
            self._epg_antworten[token] = data

        import threading
        threading.Thread(target=_fetch, daemon=True).start()
        self._epg_poll_start()

    def _epg_poll_start(self):
        """Laesst den Umfrage-Timer laufen (er wird einmalig angelegt)."""
        self._epg_poll_ticks = 0
        try:
            if getattr(self, "_epg_poll_timer", None) is None:
                self._epg_poll_timer = eTimer()
                self._epg_poll_timer.callback.append(self._epg_poll)
            self._epg_poll_timer.start(200, True)
        except Exception:
            pass

    def _epg_poll(self):
        """Im Mainloop: Antwort des EPG-Threads in die Zeile setzen."""
        if getattr(self, "_closed", False):
            return
        antworten = getattr(self, "_epg_antworten", None) or {}
        token = getattr(self, "_epg_token", 0)
        if token not in antworten:
            # Antwort noch unterwegs: weitersehen, hoechstens 15 s.
            self._epg_poll_ticks += 1
            if self._epg_poll_ticks < 75:
                self._epg_poll_start()
            return
        data = antworten.pop(token)
        cur = self._current_stream()
        if not cur or cur.get("stream_id") != getattr(self, "_epg_sid", None):
            return  # veraltet — Sender hat gewechselt
        listings = (data or {}).get("epg_listings", []) or []
        if not listings:
            # 0.5.33: Fallback auf das Backup-EPG (Panel-XML über den
            # eigenen Server) — genau dafür ist es da, wenn der
            # Line-Server kein short_epg liefert (gemessen: 0 listings).
            self._epg_backup_show()
            return
        # Nach der Uhr waehlen, nicht nach Position: Die Antwort kann aelter
        # sein als die Uhr (die Liste bleibt ja offen, waehrend eine Sendung
        # endet). Gezeigt wird die Sendung, die jetzt laeuft; fehlt sie in
        # der Antwort, bleibt der erste Eintrag.
        jetzt_ts = time.time()

        def _zeit(auf):
            return _zahl(auf.get("start_timestamp")), _zahl(auf.get("stop_timestamp"))

        now = listings[0]
        for auf in listings:
            beginn, ende = _zeit(auf)
            if beginn and beginn <= jetzt_ts < ende:
                now = auf
                break
        jetzt = _("Jetzt: %s  (%s–%s)") % (
            _b64(now.get("title", "")),
            _fmt_time(now.get("start", "")),
            _fmt_time(now.get("end", "")),
        )
        danach = ""
        folge = None
        for auf in listings:
            beginn, _e = _zeit(auf)
            if beginn > jetzt_ts and (folge is None or beginn < _zeit(folge)[0]):
                folge = auf
        if folge is None and len(listings) > 1:
            folge = listings[1] if listings[1] is not now else None
        if folge is not None and folge is not now:
            danach = _("    ·    Danach: %s  (%s)") % (
                _b64(folge.get("title", "")),
                _fmt_time(folge.get("start", "")),
            )
        self._epg_anzeigen(jetzt, danach, _zahl(now.get("start_timestamp")),
                           _zahl(now.get("stop_timestamp")))

    def _epg_aus_cache(self):
        """Zeigt Jetzt/Danach sofort aus dem EPG-Cache der Box (ohne Netz).

        True, wenn der Cache eine laufende Sendung fuer den Sender kennt —
        dann braucht es keine Anfrage an die Anbieter-Line. False, wenn er
        den Sender nicht kennt oder noch nicht geladen ist; dann fragt die
        Anbieter-Line im Hintergrund.
        """
        try:
            from . import epgbackup
            if not epgbackup.ready():
                # Stoesst nur den Hintergrund-Lader an (kein Netz im Mainloop).
                epgbackup.ensure_loaded()
                return False
            ch = self._current_stream()
            # epg_name: bei einer eigenen Wiedergabeliste der dortige Sendername
            # fuer das Programm (tvg-name/tvg-id); sonst der angezeigte Name.
            name = (ch or {}).get("epg_name") or (ch or {}).get("name") or ""
            # 0.5.42: Bei einem Sender des Empfaengers kommt das Programm aus
            # dem Programmspeicher der Box (geliefert vom Tuner).
            from . import dvb
            ref = (ch or {}).get("dvb_ref") or ""
            # Auch ein Sender der Anbieter-Line bekommt das Programm des eigenen
            # Empfangs, wenn die Box ihn unter diesem Namen fuehrt.
            von_der_box = (dvb.jetzt_danach(ref) if ref else None) or dvb.programm_fuer_name(name)
            now_ev, next_ev = von_der_box if von_der_box else epgbackup.lookup(name)
            if not now_ev:
                return False
            start, stop, titel = now_ev
            jetzt = _("Jetzt: %s  (%s–%s)") % (titel, _uhr(start), _uhr(stop))
            danach = ""
            if next_ev:
                danach = _("    ·    Danach: %s  (%s)") % (next_ev[2], _uhr(next_ev[0]))
            self._epg_anzeigen(jetzt, danach, start, stop)
            return True
        except Exception:
            return False

    def _epg_cache_takt(self):
        """Laesst den Minuten-Takt laufen (wird einmalig angelegt)."""
        try:
            if getattr(self, "_epg_cache_timer", None) is None:
                timer = eTimer()
                timer.callback.append(self._epg_cache_nachsehen)
                self._epg_cache_timer = timer
            self._epg_cache_timer.start(60000)
        except Exception:
            pass

    def _epg_cache_nachsehen(self):
        """Minuetlich (Timer-Aufruf, darf nie eine Ausnahme ausloesen): den
        markierten Sender neu aus dem Cache lesen — nach einem Programmwechsel
        oder wenn der Hintergrund einen frischeren Stand geladen hat. Nur
        Lesen aus dem Cache, keine Anfrage."""
        try:
            if getattr(self, "_closed", False):
                return
            if self._epg_aus_cache():
                return
            # Der Cache kennt gerade keine laufende Sendung fuer den Sender.
            # Steht noch eine beendete Sendung aus der Anbieter-Line auf dem
            # Bildschirm, wird die Line jetzt neu gefragt (hoechstens einmal
            # je Minute, erst nach dem Ende der angezeigten Sendung).
            if getattr(self, "_epg_stop", 0) and self._epg_stop <= time.time():
                self._update_epg()
        except Exception:
            pass

    def _epg_anzeigen(self, jetzt, danach="", start=0, stop=0):
        """Zeigt das Programm des markierten Senders.

        Mit Vorschaufenster steht es in der Karte darunter (Titel der
        laufenden Sendung, Laufzeitbalken, Danach-Titel), sonst in einer
        Zeile unter der Liste.
        """
        self._epg_start, self._epg_stop = start or 0, stop or 0
        try:
            if getattr(self, "_epg_karte", False):
                self["epg"].setText(jetzt)
                self["epg_next"].setText(
                    danach.split("·")[-1].strip() if danach else "")
            else:
                self["epg"].setText(jetzt + danach)
        except Exception:
            pass
        self._epg_balken()

    def _epg_balken(self):
        """Laufzeitbalken: wie weit die laufende Sendung schon ist (alle 30 s neu)."""
        try:
            if not getattr(self, "_epg_karte", False):
                return
            timer = getattr(self, "_epg_balken_timer", None)
            start, stop = self._epg_start, self._epg_stop
            if stop > start > 0:
                prozent = max(0, min(100, int((time.time() - start) * 100
                                              / (stop - start))))
                self["epg_progress"].setValue(prozent)
                self["epg_progress"].show()
                if timer is not None:
                    timer.start(30000)
                return
            self["epg_progress"].hide()
            if timer is not None:
                timer.stop()
        except Exception:
            pass

    def _epg_backup_show(self):
        """0.5.33: Jetzt/Danach aus dem Backup-EPG (epgbackup) anzeigen.

        Läuft synchron im Mainloop, bedient aber nur den RAM-Index
        (al le_sendungen löst keine Downloads aus). Ohne geladenen Index
        bleibt die Zeile leer — ensure_loaded() ist über refresh_if_stale
        angestoßen und beim nächsten Timer-Tick ist das Backup da.
        """
        try:
            from .epgbackup import alle_sendungen, ensure_loaded
        except Exception:
            return
        ch = self._current_stream()
        name = (ch or {}).get("name") or ""
        if not name:
            return
        ensure_loaded()
        import time as _time
        jetzt = _time.time()
        prog = alle_sendungen(name)
        if not prog:
            self._epg_anzeigen(_("Keine EPG-Daten"))
            return
        current = [p for p in prog if p[0] <= jetzt <= p[1]]
        if not current:
            # Sender hat Programm umgebaut, aber Cache ist frisch —
            # dann den nächsten Einstieg als Hinweis zeigen.
            nxt = [p for p in prog if p[0] > jetzt][:1]
            if nxt:
                self._epg_anzeigen(_("(Backup) Naechste: %s (%s)" % (
                    nxt[0][2],
                    _fmt_time(_time.strftime("%H:%M:%S", _time.localtime(nxt[0][0]))))))
            else:
                self._epg_anzeigen(_("Keine EPG-Daten"))
            return
        s, e, titel = current[0]
        naechste = [p for p in prog if p[0] > jetzt][:1]
        jetzt_txt = _("Jetzt: %s  (%s–%s)  [Backup]") % (
            titel,
            _fmt_time(_time.strftime("%H:%M:%S", _time.localtime(s))),
            _fmt_time(_time.strftime("%H:%M:%S", _time.localtime(e))),
        )
        danach = ""
        if naechste:
            danach = _("    ·    Danach: %s  (%s)") % (
                naechste[0][2],
                _fmt_time(_time.strftime("%H:%M:%S", _time.localtime(naechste[0][0]))),
            )
        self._epg_anzeigen(jetzt_txt, danach, s, e)

    def on_red(self):
        """ROT = Aufnahme starten/stoppen für den markierten Sender."""
        ch = self._current_stream()
        if not ch:
            return
        name = ch.get("name", "Sender")
        stream_id = ch.get("stream_id")
        url = self.api.creds.stream_url(stream_id, "ts")

        rec = recorder.get_recorder()
        if rec.recording:
            path = rec.stop()
            self.session.open(
                MessageBox, _("Aufnahme beendet:\n%s") % path,
                MessageBox.TYPE_INFO, timeout=5)
        else:
            def _starten(ja):
                if not ja:
                    return
                recorder.ask_recording(self.session, url, name,
                                       api=self.api, stream_id=stream_id)

            # Erst warnen, dann die eigentliche Aufnahmefrage — sonst
            # startet die Aufnahme und der Nutzer merkt zu spaet, dass er
            # nicht mehr umschalten kann.
            self.session.openWithCallback(
                _starten, MessageBox,
                _("Aufnahme starten: %s\n\n%s\n\nFortfahren?")
                % (name, recorder.verbindungs_hinweis(self.api)),
                MessageBox.TYPE_YESNO)

    def on_info(self):
        """EPG/INFO = EPG-Ansicht des markierten Senders öffnen."""
        ch = self._current_stream()
        if not ch:
            return
        from .epg import EpgScreen
        self.session.open(
            EpgScreen, self.api, ch.get("stream_id"), ch.get("name", ""))
