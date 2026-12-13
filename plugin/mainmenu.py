# -*- coding: utf-8 -*-
"""Smartys IPTV — Hauptmenü-Screen (Vollbild, alle Auflösungen)."""

from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList

from . import _
from .config import Config
from . import theme

# 0.5.33: Hält den verzögerten Re-Zap-Timer am Leben (er muss überleben,
# dass der Screen schon geschlossen ist).
_zap_timer = None

# 0.5.34: Vom plugin.main() FRUEH gemerkter TV-Sender (VOR dem Screen-
# Öffnen). Das Hauptmenü nutzt ihn, wenn seine eigene Abfrage None
# liefert — so geht der Rückkanal nicht mehr verloren.
_VORGER_SERVICE = None


def _debug(msg):
    """0.5.33: Anhängen an /home/root/logs/smarty_debug.log.

    Dient der Diagnose der Kanal-Rückkehr beim Player-Ende — der
    Enigma2-Stdout wird sonst nirgends geloggt.
    """
    from . import diag
    diag.log(msg)


def _ref_is_leer(ref):
    """True, wenn ref eine leere eServiceReference ist ('nichts läuft').

    playService(mit leerer Referenz) würde nur den Service stoppen
    (schwarzes Bild) statt zu einem Sender zurückzuschalten.
    """
    try:
        from enigma import eServiceReference
        return str(ref) == str(eServiceReference())
    except Exception:
        return False


def _spata_zap(nav, ref):
    """Verzögerter Re-Zap NACH dem Screen-Close (Belt-and-Braces).

    playService ist asynchron; wenn der erste Zap beim Zuordnen des
    Screen-Wechsels verloren geht, fängt dieser nach 400 ms ab.
    """
    global _zap_timer
    try:
        from enigma import eTimer

        def _mach():
            try:
                nav.playService(ref)
                _debug("exit: verspäteter Re-Zap ausgeführt")
            except Exception as _e:
                _debug("exit: verspäteter Re-Zap FAILED: %s" % _e)

        t = eTimer()
        t.timeout.connect(_mach)
        t.start(400, True)
        _zap_timer = t
    except Exception as _e:
        _debug("exit: Re-Zap-Timer FAILED: %s" % _e)


class MainMenuScreen(Screen):
    def __init__(self, session):
        self.skin = theme.build_skin(
            "SmartysMainMenu",
            tasten=[(theme.TASTE_OK, "OK", _("Auswahl")), (None, "EXIT", _("Beenden"))])
        Screen.__init__(self, session)
        self.session = session
        self.cfg = Config().load()

        self["header"] = Label(_("Menü"))
        self["subtitle"] = Label(_("Live-TV · Filme · Serien"))
        self["list"] = MenuList([])
        self["status"] = Label(_(""))

        # 0.5.30: Den TV-Sender merken, der lief bevor der Player gestartet
        # ist — beim Beenden wird dieser Sender zurückgeholt (statt schwarz
        # dazubleiben).
        # 0.5.34: ZUERST den Sender nutzen, den plugin.main() FRUEH gemerkt
        # hat (VOR dem Screen-Open). Im __init__ ist currentlyPlayingService-
        # Reference zu diesem Build mitunter schon None — dann ist der
        # früh gemerkte Wert der Retter der Rueckschaltung.
        self._prev_service = _VORGER_SERVICE
        if self._prev_service is None or _ref_is_leer(self._prev_service):
            try:
                nav = self.session.nav
                ref = nav.currentlyPlayingServiceReference
                # 0.5.33 FIX: Auf openATV 8.1 ist currentlyPlayingServiceReference
                # eine PROPERTY (gibt direkt die eServiceReference zurück), KEINE
                # Methode. Der alte Code rief sie mit "()" auf -> "'eServiceReference'
                # object is not callable" -> Exception -> prev=None -> die
                # Rueckschaltung lief seit 0.5.30 NIE. Robust beide Faelle abfangen:
                # Property-Wert direkt nehmen, nur bei einer Methode aufrufen.
                if callable(ref):
                    ref = ref()
                self._prev_service = ref
            except Exception as _e:
                self._prev_service = None
                _debug("capture exception: %s" % _e)
        # 0.5.33: Diagnose — was wurde überhaupt gemerkt?
        _debug("Hauptmenü geöffnet, prev service: %r" % (self._prev_service,))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.ok,
                # 0.5.25: EXIT im Hauptmenue fragt nach, ob der Player
                # wirklich beendet werden soll (statt plötzlich zu schliessen).
                "cancel": self.exit_confirm,
            },
        )
        self.onLayoutFinish.append(self._refresh)

    def exit_confirm(self):
        from Screens.MessageBox import MessageBox
        self.session.openWithCallback(
            self._exit_bestaedigt,
            MessageBox,
            _("Willst du den Player wirklich beenden?"),
            MessageBox.TYPE_YESNO)

    def _exit_bestaedigt(self, ja):
        if not ja:
            _debug("exit: abgebrochen (ja=%r)" % (ja,))
            return
        # 0.5.30: Zum TV-Sender zurückschalten, der lief bevor der Player
        # gestartet wurde. Nur wenn wir einen gemerkten Service haben —
        # sonst den aktuellen Service sauber stoppen.
        prev = self._prev_service
        nav = self.session.nav
        # 0.5.33: Eine leere Referenz ('nichts läuft') ist kein gültiges
        # Ziel — playService(leer) würde nur stoppen (schwarz), nicht
        # zurückschalten.
        gueltig = prev is not None and not _ref_is_leer(prev)
        _debug("exit: prev=%r gueltig=%s" % (prev, gueltig))
        # 0.5.33 FIX (Decoder-Reset — vom Nutzer diagnostiziert): Nach dem
        # Player-Ende haelt der Kernel-Decoder den letzten Gstreamer-Frame im
        # VIDEO_FREEZE-Zustand — das Bild bleibt als STANDBILD haengen. Ein
        # nacktes stopService() gibt den Decoder NICHT frei. playService(leere
        # Referenz) schaltet den Service komplett ab und wirft den
        # Kernel-Decoder neu an, damit der naechste playService-Call (unser
        # DVB-Ziel) sauber startet (VIDEO_PLAY statt FREEZE). Genau der
        # bewahrte Weg aus dem Vorschau-Pfad (channellist, 0.5.31).
        try:
            from enigma import eServiceReference
            nav.playService(eServiceReference())
            _debug("exit: Decoder-Reset (playService leer) ausgelöst")
        except Exception as _e:
            _debug("exit: Decoder-Reset FAILED: %s" % _e)
        if gueltig:
            try:
                nav.playService(prev)
                _debug("exit: playService(prev) ausgelöst")
            except Exception as _e:
                _debug("exit: playService(prev) FAILED: %s" % _e)
                try:
                    nav.stopService()
                except Exception:
                    pass
        else:
            _debug("exit: kein gültiger prev -> stopService")
            try:
                nav.stopService()
            except Exception:
                pass
        self.close(True)
        # 0.5.33: Belt-and-Braces — nach dem Screen-Close (400 ms) noch
        # einmal zum gemerkten Sender zapfen, falls der erste Zap beim
        # Screen-Wechsel verloren ging.
        if gueltig:
            _spata_zap(nav, prev)

    def _refresh(self):
        from . import playlist
        from . import dvb
        paired = bool(self.cfg.providers())
        locked = self.cfg.is_locked()
        eigene = playlist.dateien()
        entries = []
        # Der Demo-Einstieg ist nur für Nutzer OHNE Line sinnvoll. Mit
        # hinterlegter Line wäre er ein irreführender Umweg.
        if not paired:
            entries.append((_("▶ Im Demo-Modus starten"), self.open_demo))
        # 0.5.41: Eigene Wiedergabelisten (M3U) liegen auf der Box und sind
        # ohne Line nutzbar — jede bekommt ihren eigenen Eintrag.
        for name, _pfad in eigene:
            entries.append((_("Wiedergabeliste: %s") % name,
                            (lambda n=name: self.open_playlist(n))))
        entries += [
            (_("Live-TV"), self.open_live),
            (_("Filme (VOD)"), self.open_vod),
            (_("Serien"), self.open_series),
            (_("Suche"), self.open_search),
            (_("Timer-Aufnahmen"), self.open_timers),
            (_("Einstellungen"), self.open_prefs),
            (_("Line lokal eingeben"), self.open_line_entry),
            (_("Pairing"), self.open_settings),
        ]
        self["list"].setList([(label, fnc) for label, fnc in entries])
        if locked:
            self["status"].setText(_("Gesperrt — Sicherheits-Passwort eingeben"))
        elif paired:
            self["status"].setText(_("Verbunden · Line verschlüsselt gespeichert"))
        elif dvb.aktiv(self.cfg):
            gewaehlt = set(dvb.auswahl(self.cfg)[0])
            namen = ", ".join(b["name"] for b in dvb.bouquets() if b["key"] in gewaehlt)
            self["status"].setText(
                _("Eigener Empfang übernommen (%s) · Live-TV öffnen") % namen[:60])
        elif eigene:
            self["status"].setText(
                _("Eigene Wiedergabeliste auf der Box gefunden: %s") % eigene[0][0])
        else:
            self["status"].setText(
                _("Demo-Modus — öffentliche Sender (ohne Line)"))

    def ok(self):
        sel = self["list"].getCurrent()
        if sel:
            sel[1]()

    def _unlock_or(self, target):
        """Öffnet den Entsperren-Screen, wenn die Line verschlüsselt+gesperrt ist."""
        if self.cfg.is_locked():
            from .lineentry import UnlockScreen
            self.session.open(UnlockScreen, target=target)
            return True
        return False

    def open_demo(self):
        # Direkter Einstieg in den Demo-Modus (legale öffentliche Sender).
        from .demo import DemoListScreen
        self.session.open(DemoListScreen, self.cfg)

    def open_playlist(self, name):
        """Eigene Wiedergabeliste (M3U) direkt von der Box: Senderliste mit
        Gruppen, Favoriten, Vorschau und Programm — ohne Line, ohne Panel."""
        from .categories import CategoryListScreen
        from .channellist import LiveListScreen
        self.cfg.playlist_name = name
        self.session.open(
            CategoryListScreen, self.cfg, "live_categories",
            LiveListScreen, _("Wiedergabeliste: %s") % name, _("Sender wählen"))

    def open_live(self):
        if self._unlock_or("live"):
            return
        self.cfg.playlist_name = None
        if not self.cfg.providers():
            from . import playlist
            eigene = playlist.dateien()
            if eigene:
                # Ohne Line, aber mit eigener Wiedergabeliste: diese zeigen.
                self.open_playlist(eigene[0][0])
                return
            from . import dvb
            if dvb.aktiv(self.cfg):
                # Ohne Line, mit Sendern des Empfaengers: sie stehen als
                # eigene Gruppen in der Senderliste.
                from .categories import CategoryListScreen
                from .channellist import LiveListScreen
                self.session.open(
                    CategoryListScreen, self.cfg, "live_categories",
                    LiveListScreen, _("Live-TV"), _("Sender wählen"))
                return
            # Demo-Modus: legale öffentliche Sender, damit man ohne Line testet.
            from .demo import DemoListScreen
            self.session.open(DemoListScreen, self.cfg)
            return
        from .categories import CategoryListScreen
        from .channellist import LiveListScreen
        self.session.open(
            CategoryListScreen, self.cfg, "live_categories",
            LiveListScreen, _("Live-TV"), _("Sender wählen"))

    def open_vod(self):
        if self._unlock_or("vod"):
            return
        self.cfg.playlist_name = None
        if not self.cfg.providers():
            # Ohne Line gibt es keine Filme — statt einer Fehlerzeile in der
            # Liste eine kurze Erklärung.
            from Screens.MessageBox import MessageBox
            self.session.open(
                MessageBox,
                _("Filme und Serien brauchen eine Anbieter-Line. Eigener Empfang "
                  "und eigene Wiedergabelisten laufen auch ohne Line."),
                MessageBox.TYPE_INFO, timeout=8)
            return
        from .categories import CategoryListScreen
        from .vodlist import VodListScreen
        self.session.open(
            CategoryListScreen, self.cfg, "vod_categories",
            VodListScreen, _("Filme"), _("Video-on-Demand"))

    def open_series(self):
        if self._unlock_or("series"):
            return
        self.cfg.playlist_name = None
        if not self.cfg.providers():
            from Screens.MessageBox import MessageBox
            self.session.open(
                MessageBox,
                _("Filme und Serien brauchen eine Anbieter-Line. Eigener Empfang "
                  "und eigene Wiedergabelisten laufen auch ohne Line."),
                MessageBox.TYPE_INFO, timeout=8)
            return
        from .categories import CategoryListScreen
        from .serieslist import SeriesListScreen
        self.session.open(
            CategoryListScreen, self.cfg, "series_categories",
            SeriesListScreen, _("Serien"), "Staffeln & Episoden")

    def open_search(self):
        if self._unlock_or("search"):
            return
        from .search import SearchScreen
        self.session.open(SearchScreen, self.cfg)

    def open_timers(self):
        from .timerlist import TimerListScreen
        self.session.open(TimerListScreen)

    def open_settings(self):
        from .pairing import PairingScreen
        self.session.open(PairingScreen)

    def open_line_entry(self):
        from .lineentry import LineEntryScreen
        self.session.open(LineEntryScreen)

    def open_prefs(self):
        from .settings import SettingsScreen
        self.session.open(SettingsScreen)
