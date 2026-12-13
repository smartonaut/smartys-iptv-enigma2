# -*- coding: utf-8 -*-
"""Smartys IPTV — gemeinsame Basisklasse für Listen-Screens.

Jeder Listen-Screen: Vollbild, Logo, Header, Untertitel, Liste, Status.
Der Skin wird zur Laufzeit auf die aktuelle OSD-Auflösung skaliert.
"""

from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList

from . import _
from .api import Credentials, XtreamApi
from . import theme


class BaseListScreen(Screen):
    """Basis für Live-TV / VOD / Serien-Listen.

    Konstruktor akzeptiert optional category_id (Filter) und Header/Untertitel,
    damit die Kategorie-Navigation die Folgeliste steuern kann.
    """

    screen_name = "SmartysList"
    header_text = ""
    subtitle_text = ""
    # Unterklassen setzen True, um ein Pig-Vorschaufenster einzublenden.
    preview = False
    # Tasten-Hinweise unten im Screen.
    footer = ""
    # Unterklassen setzen True, um ein EPG-Label (jetzt/danach) zu zeigen.
    epg = False
    # Unterklassen setzen True, um eine Picon-Pixmap (Senderlogo) zu zeigen.
    picon = False

    def __init__(self, session, cfg, category_id=None,
                 header_text=None, subtitle_text=None):
        self.skin = theme.build_skin(self.screen_name, preview=self.preview,
                                     footer=self.footer, tasten=getattr(self, "tasten", None), epg=self.epg,
                                     picon=self.picon)
        Screen.__init__(self, session)
        self.session = session
        self.cfg = cfg
        self.category_id = category_id
        if header_text is not None:
            self.header_text = header_text
        if subtitle_text is not None:
            self.subtitle_text = subtitle_text

        self.api = self._build_api()

        self["header"] = Label(_(self.header_text))
        self["subtitle"] = Label(_(self.subtitle_text))
        self["list"] = MenuList([])
        self["status"] = Label(_(""))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "InfoActions", "EPGActions"],
            {
                "ok": self.on_select,
                "cancel": self.close,
                "red": self.on_red,
                "yellow": self.on_yellow,
                "blue": self.on_blue,
                "info": self.on_info,
                "epg": self.on_info,
            },
        )
        self.onLayoutFinish.append(self._load)
        # Nur Protokoll, nichts veraendert: Einmal je Receiverstart festhalten,
        # mit welchem Mass der Player sein Menue zeichnet und was Enigma2 daraus
        # gemacht hat. So laesst sich ein verkleinert gezeichnetes Menue (nur auf
        # einzelnen Receivern) an den Zahlen erkennen.
        self.onLayoutFinish.append(self.diag_geometrie)

    def diag_geometrie(self):
        try:
            from enigma import getDesktop
            d = getDesktop(0)
            d_w, d_h = int(d.size().width()), int(d.size().height())
            try:
                b = d.bounds()
                rand = "%d,%d %dx%d" % (b.left(), b.top(), b.width(), b.height())
            except Exception:
                rand = "-"
        except Exception as e:
            d_w = d_h = 0
            rand = "Fehler %s" % e
        inst = getattr(self, "instance", None)
        fenster = "-"
        if inst is not None:
            p, g = inst.position(), inst.size()
            fenster = "%d,%d %dx%d" % (p.x(), p.y(), g.width(), g.height())
        kopf = "-"
        try:
            k = self["header"].instance
            if k is not None:
                p, g = k.position(), k.size()
                kopf = "%d,%d %dx%d (angefragt %d,%d)" % (p.x(), p.y(), g.width(), g.height(), theme.scale(126), theme.scale_y(40))
        except Exception:
            pass
        try:
            from . import diag
            diag.log("Menue-Mass: Player rechnet %dx%d | Enigma2-Arbeitsflaeche %dx%d | darin freie Flaeche %s | Fenster %s | Kopf %s" % (
                int(theme.osd_size()[0]), int(theme.osd_size()[1]), d_w, d_h, rand, fenster, kopf))
        except Exception:
            pass

    def _build_api(self):
        # 0.5.41: Eine gewaehlte eigene Wiedergabeliste (M3U) kommt vor dem Anbieter.
        from . import playlist
        from . import dvb
        eigene = playlist.api_fuer(self.cfg)
        if eigene is not None:
            return dvb.umhuellen(self.cfg, eigene)
        providers = self.cfg.providers()
        if not providers:
            return dvb.umhuellen(self.cfg, None)
        p = providers[0]
        return dvb.umhuellen(self.cfg, XtreamApi(
            Credentials(p["server_url"], p["username"], p["password"])))

    # --- von Unterklassen zu implementieren ---

    def _fetch(self):
        """Lädt die Einträge; liefert (liste_von_dicts, status_text) oder wirft ApiError."""
        raise NotImplementedError

    def _on_select(self, item):
        """Wird bei OK auf einen Eintrag gerufen."""
        raise NotImplementedError

    # --- optional: ROT-Taste (Aufnahme) — Standard: ignorieren ---

    def on_red(self):
        pass

    # --- optional: GELB-Taste (Favorit) — Standard: ignorieren ---

    def on_yellow(self):
        pass

    # --- optional: BLAU-Taste (Sortierung) — Standard: ignorieren ---

    def on_blue(self):
        pass

    # --- optional: EPG/INFO-Taste — Standard: ignorieren ---

    def on_info(self):
        pass

    # --- gemeinsam ---

    def _load(self):
        if not self.api:
            self["list"].setList([(_("Nicht verbunden"), None)])
            return
        try:
            items, status = self._fetch()
        except Exception as e:
            # 0.5.28: Traceback in eine DATEI schreiben — stdout der
            # Enigma2-Instanz wird sonst nirgends geloggt und die
            # Fehlerdianostik bleibt blind.
            from . import diag
            diag.log("BaseListScreen._load: %s" % e)
            self["list"].setList([(_("Fehler: %s") % str(e), None)])
            return
        self["list"].setList(items)
        self["status"].setText(status)

    def on_select(self):
        sel = self["list"].getCurrent()
        if not sel or not sel[1]:
            return
        self._on_select(sel[1])
