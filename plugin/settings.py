# -*- coding: utf-8 -*-
"""Smartys IPTV — Einstellungsmenü."""

from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList

from . import _
from . import theme
from .config import Config
from .recdir import RecDirScreen, freier_platz


# (config-key, Anzeigename) — Boolean-Optionen, die mit OK getoggelt werden.
OPTIONS = [
    ("timeshift", _("Timeshift (Pause = automatische Aufnahme)")),
    ("confirm_switch", _("Umschalt-Schutz (Abfrage bei laufender Aufnahme)")),
    ("preview", _("Vorschau (PIP) in der Senderliste")),
    ("show_in_main_menu", _("Im Hauptmenü anzeigen (wie XStreamity)")),
    ("tls_verify", _("Zertifikatsprüfung bei HTTPS-Lines")),
]

# Sortiermodi — muessen zu channellist.LiveListScreen.SORT_MODES passen.
SORT_REIHENFOLGE = ("original", "az", "za", "fav_first")
SORT_NAMEN = {
    "original": _("Reihenfolge des Anbieters"),
    "az": _("Alphabetisch A-Z"),
    "za": _("Alphabetisch Z-A"),
    "fav_first": _("Favoriten zuerst"),
}


class SettingsScreen(Screen):
    def __init__(self, session):
        # WICHTIG: Skin muss VOR Screen.__init__ gesetzt werden, sonst baut
        # Enigma2 den Screen mit dem Default-Skin (siehe alle anderen Screens).
        self.skin = theme.build_skin(
            "SmartysSettings", logo=True,
            tasten=[(theme.TASTE_OK, "OK", _("Ändern")), (None, "EXIT", _("Zurück"))])
        Screen.__init__(self, session)
        self.session = session
        self.cfg = Config().load()
        # Die Abfrage der externen Adresse laeuft ueber einen Timer; er
        # muss mit dem Bildschirm enden.
        self.onClose.append(self._timer_stopp)

        self["header"] = Label(_("Einstellungen"))
        self["subtitle"] = Label(_("Optionen"))
        self["list"] = MenuList([])
        self["status"] = Label(_(""))

        self._wan_cached = None
        self._refresh_wan_ip()

        self["actions"] = ActionMap(
            ["OkCancelActions"],
            {
                "ok": self._toggle,
                "cancel": self.close,
            },
        )

        self._rebuild()

    def _rebuild(self):
        """Baut die Liste neu auf.

        Jede Zeile traegt einen Aktionstyp als zweites Element:
        ("bool", key)     — AN/AUS
        ("rec", None)     — Aufnahmeverzeichnis waehlen
        ("sort", None)    — Sortierung durchschalten
        ("hidden", None)  — ausgeblendete Gruppen zuruecksetzen
        ("cache", None)   — EPG-/Logo-Cache verwerfen und neu laden
        """
        entries = []
        for key, label in OPTIONS:
            val = bool(self.cfg.get(key, False))
            entries.append((self._fmt(label, val), ("bool", key)))

        # Aufnahmeverzeichnis — jetzt aenderbar, mit freiem Platz daneben.
        rec_dir = self.cfg.get("rec_dir", "/media/hdd/movie")
        frei = freier_platz(rec_dir)
        zusatz = _("  (%.1f GB frei)") % frei if frei is not None else ""
        entries.append((
            _("Aufnahme-Verzeichnis:  %s%s") % (rec_dir, zusatz),
            ("rec", None)))

        # Sortierung
        modus = self.cfg.get("sort_mode", "original")
        entries.append((
            _("Sortierung Senderliste:  %s")
            % SORT_NAMEN.get(modus, SORT_NAMEN["original"]),
            ("sort", None)))

        # 0.5.41: Eigene Wiedergabeliste (M3U) — der Ordner auf der Box steht
        # hier im Bild, damit man weiss, wohin die Datei gehoert.
        from . import playlist
        anzahl = len(playlist.dateien())
        entries.append((
            _("Eigene Wiedergabeliste (M3U):  %s  ·  %s")
            % (playlist.ORDNER,
               _("eine Datei") if anzahl == 1 else _("%d Dateien") % anzahl),
            ("playlist", None)))

        # 0.5.42: Sender des eigenen Empfangs (Bouquets der Box)
        from . import dvb
        try:
            bouquets = dvb.bouquets()
        except Exception:
            bouquets = []
        gewaehlt = dvb.auswahl(self.cfg)[0]
        if bouquets:
            entries.append((
                _("Sender des Empfängers:  %d von %d Bouquets  (OK = wählen)")
                % (len(gewaehlt), len(bouquets)), ("dvb", None)))
        else:
            entries.append((_("Sender des Empfängers:  keine Liste auf der Box gefunden"),
                            ("dvb", None)))

        # Ausgeblendete Gruppen — je Bereich getrennt gezaehlt
        anzahl = sum(len(v) for v in self._versteckte().values())
        if anzahl:
            entries.append((
                _("Ausgeblendete Gruppen:  %d  (OK = alle wieder zeigen)") % anzahl,
                ("hidden", None)))
        else:
            entries.append((
                _("Ausgeblendete Gruppen:  keine"), ("hidden", None)))

        entries.append((
            _("Cache & Logos leeren  (EPG/Daten neu laden)"), ("cache", None)))

        # 0.5.19: Line-Verbindung direkt aus den Einstellungen testen
        entries.append((
            _("Line aktualisieren  (Verbindung testen)"), ("line", None)))

        # 0.5.22: LAN-IP nicht mehr als Listen-Eintrag, sondern im Footer
        # (Statuszeile) zusammen mit WAN-IP und App-Version.
        self["list"].setList(entries)
        self._update_footer()

    def _fmt(self, label, val):
        return "%s   [%s]" % (label, "AN" if val else "AUS")

    def _toggle(self):
        cur = self["list"].getCurrent()
        if not cur or not cur[1]:
            return
        art, key = cur[1]

        if art == "rec":
            self._waehle_verzeichnis()
            return
        if art == "sort":
            self._naechste_sortierung()
            return
        if art == "hidden":
            self._zeige_versteckte()
            return
        if art == "cache":
            self._cache_leeren()
            return
        if art == "line":
            self._line_aktualisieren()
            return
        if art == "playlist":
            self._playlists_zeigen()
            return
        if art == "dvb":
            # Bouquets und Sender des Empfaengers waehlen; danach die Zeile
            # neu aufbauen, damit die Zahl stimmt.
            from .dvbwahl import DvbWahlScreen
            # Der Rueckruf kommt ohne Argument, wenn das Menue mit EXIT
            # schliesst — eine Funktion mit Pflichtfeld liess Enigma2 abstuerzen.
            self.session.openWithCallback(
                lambda *_a, **_k: self._rebuild(), DvbWahlScreen)
            return
        if art == "wanip":
            self._refresh_wan_ip()
            return

        val = bool(self.cfg.get(key, False))
        self.cfg.set(key, not val)
        try:
            self.cfg.save()
        except Exception:
            pass
        self._rebuild()
        # Der Menüpunkt wird beim Laden der Plugins festgelegt — die
        # Umschaltung greift deshalb erst nach einem Neuladen. Ohne diesen
        # Hinweis sucht man den Eintrag vergebens im Hauptmenü.
        if key == "show_in_main_menu":
            ziel = _("Hauptmenü") if not val else _("Erweiterungen (Plugins)")
            self.session.openWithCallback(
                self._neustart,
                MessageBox,
                _("Der Einstieg erscheint künftig unter: %s.\n\n"
                  "Das wirkt erst nach einem Neuladen der Oberfläche. "
                  "Jetzt neu laden?") % ziel,
                MessageBox.TYPE_YESNO,
            )

    def _cache_leeren(self):
        """EPG und Logos verwerfen; die gespeicherte Line bleibt unveraendert."""
        from . import epgbackup, picon
        epgbackup.clear_cache()
        picon.clear_cache()
        epgbackup.ensure_loaded()
        self["status"].setText(
            _("EPG- und Logo-Cache gelöscht. EPG wird neu geladen."))

    def _playlists_zeigen(self):
        """OK auf der Zeile der eigenen Wiedergabeliste: neu einlesen und melden."""
        from . import playlist
        eigene = playlist.dateien()
        if not eigene:
            self["status"].setText(_(
                "Noch keine Datei. Im Pairing hochladen (Handy oder PC) oder per FTP in den Ordner legen."))
            return
        self["status"].setText(_("Gefunden: %s") % ", ".join(name for name, _pfad in eigene))

    def _line_aktualisieren(self):
        """0.5.18: Die Line testen und das Ergebnis klar melden.

        Ruft die Authentifizierung der ersten Line auf und zeigt das
        Ergebnis in der Statuszeile. Die Senderlisten (Live TV, Filme,
        Serien) laden ohnehin bei jedem Oeffnen neu vom Server.
        """
        from .api import XtreamApi, Credentials, ApiError
        providers = self.cfg.providers()
        if not providers:
            self["status"].setText(_("Keine Line gespeichert."))
            return
        self["status"].setText(_("Line wird geprüft …"))
        p = providers[0]
        api = XtreamApi(Credentials(
            p["server_url"], p["username"], p["password"]))
        try:
            api.auth()
        except ApiError as e:
            self["status"].setText(_("Line: %s") % str(e))
            return
        except Exception:
            self["status"].setText(
                _("Line nicht erreichbar — prüfe Internet oder Server"))
            return
        self["status"].setText(
            _("Line erreichbar — Senderliste lädt beim nächsten Öffnen neu."))

    # ---- 0.5.20: LAN-/Externe IP ----
    def _lan_ip(self):
        """IP des Interface mit dem Default-Route (LAN/WLAN)."""
        import socket
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.254.254.254", 1))
            ip = s.getsockname()[0]
            s.close()
            return ip or "?"
        except Exception:
            return "?"

    def _wan_ip(self):
        """Externe IP (WAN) — non-blockierend via Thread, UI-Poll per Timer."""
        try:
            import urllib.request
            req = urllib.request.Request(
                "http://ifconfig.me/ip",
                headers={"User-Agent": "SmartysPlayer/1.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                return (r.read().decode("utf-8").strip() or "?")
        except Exception:
            return "?"

    def _refresh_wan_ip(self):
        """0.5.20: Externe IP im Hintergrund laden; Timer liest das Ergebnis ab."""
        from enigma import eTimer
        import threading
        self._e_timer = eTimer()
        self._e_timer.callback.append(self._wan_ip_poll)
        self._wan_cached = None
        threading.Thread(target=self._wan_ip_load, daemon=True).start()
        self._e_timer.start(1000, False)

    def _wan_ip_load(self):
        self._wan_cached = self._wan_ip()

    def _timer_stopp(self):
        try:
            self._e_timer.stop()
        except Exception:
            pass

    def _wan_ip_poll(self):
        self._wan_versuche = getattr(self, "_wan_versuche", 0) + 1
        if self._wan_cached or self._wan_versuche >= 15:
            # Ergebnis da (oder nach 15 s aufgegeben): Timer anhalten, sonst
            # baut er die Liste jede Sekunde neu.
            try:
                self._e_timer.stop()
            except Exception:
                pass
        self._rebuild()
        self._update_footer()

    # ---- 0.5.30: Footer mit LAN-IP, WAN-IP und App-Version ----
    # Die Version wird aus version.py gelesen, die der Build AUTOMATISCH aus
    # CONTROL/control generiert — die Anzeige stimmt IMMER mit dem
    # installierten Paket ueberein (frueher: fest verdrahtet, 0.5.22).
    try:
        from .version import APP_VERSION
    except Exception:
        APP_VERSION = "?"

    def _update_footer(self):
        try:
            self["status"].setText(
                "LAN: %s  ·  WAN: %s  ·  Smartys IPTV v%s" % (
                    self._lan_ip(),
                    self._wan_cached or _("lädt …"),
                    self.APP_VERSION))
        except Exception:
            pass

    def _waehle_verzeichnis(self):
        """Oeffnet den Ordner-Browser und uebernimmt die Auswahl."""
        aktuell = self.cfg.get("rec_dir", "/media/hdd/movie")

        def _fertig(pfad):
            if not pfad:
                return
            self.cfg.set("rec_dir", pfad)
            try:
                self.cfg.save()
            except Exception:
                pass
            self._rebuild()
            self["status"].setText(_("Aufnahmen jetzt nach: %s") % pfad)

        self.session.open(RecDirScreen, start=aktuell, callback=_fertig)

    def _naechste_sortierung(self):
        modus = self.cfg.get("sort_mode", "original")
        try:
            idx = SORT_REIHENFOLGE.index(modus)
        except ValueError:
            idx = 0
        neu = SORT_REIHENFOLGE[(idx + 1) % len(SORT_REIHENFOLGE)]
        self.cfg.set("sort_mode", neu)
        try:
            self.cfg.save()
        except Exception:
            pass
        self._rebuild()
        self["status"].setText(_("Sortierung: %s") % SORT_NAMEN.get(neu, neu))

    # Bereiche mit eigenen Ausblend-Listen (siehe categories._cfg_key)
    BEREICHE = (
        ("hidden_categories_live", _("Live-TV")),
        ("hidden_categories_vod", _("Filme")),
        ("hidden_categories_series", _("Serien")),
    )

    def _versteckte(self):
        """{Bereichsname: [ausgeblendete Gruppen]} fuer alle drei Ebenen."""
        raus = {}
        for key, name in self.BEREICHE:
            wert = self.cfg.get(key, [])
            if isinstance(wert, dict):
                namen = sorted([k for k, v in wert.items() if v])
            elif isinstance(wert, (list, tuple)):
                namen = [str(x) for x in wert]
            else:
                namen = []
            # Altbestand: die fruehere globale Liste gilt fuer Live-TV
            if not namen and key == "hidden_categories_live":
                alt = self.cfg.get("hidden_categories", [])
                if isinstance(alt, (list, tuple)):
                    namen = [str(x) for x in alt]
            raus[name] = namen
        return raus

    def _zeige_versteckte(self):
        """Zeigt die ausgeblendeten Gruppen und bietet das Zuruecksetzen an."""
        alle = self._versteckte()
        zeilen = []
        for name, namen in alle.items():
            if namen:
                zeilen.append("%s: %s" % (name, ", ".join(namen)))
        namen = zeilen
        if not namen:
            self["status"].setText(
                _("Keine Gruppen ausgeblendet (in der Kategorienliste mit GELB)"))
            return

        def _antwort(ja):
            if not ja:
                return
            for key, _name in self.BEREICHE:
                self.cfg.set(key, [])
            self.cfg.set("hidden_categories", [])
            try:
                self.cfg.save()
            except Exception:
                pass
            self._rebuild()
            self["status"].setText(_("Alle Gruppen wieder sichtbar"))

        self.session.openWithCallback(
            _antwort,
            MessageBox,
            _("Diese Gruppen sind ausgeblendet:\n\n%s\n\nAlle wieder einblenden?")
            % ("\n".join("• " + z for z in namen)),
            MessageBox.TYPE_YESNO,
        )

    def _neustart(self, ja):
        """Oberfläche neu laden — kein Box-Neustart, nur der Enigma-Autoreload."""
        if not ja:
            return
        try:
            from enigma import quitMainloop
            quitMainloop(3)
        except Exception:
            try:
                import os
                os.system("init 4; sleep 2; init 3 &")
            except Exception:
                pass
