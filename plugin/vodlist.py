# -*- coding: utf-8 -*-
"""Smartys IPTV — VOD (Filme) Liste mit Poster-Cover.

Großes Cover links (des markierten Films) + Filmliste rechts.
OK öffnet die Detailseite (Cover + Beschreibung).
"""

import os

from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList
from Components.Pixmap import Pixmap
from Tools.LoadPixmap import LoadPixmap
from enigma import eTimer

from . import _
from . import theme
from . import picon
from .api import Credentials, XtreamApi


class VodListScreen(Screen):
    """Film-Liste: Poster links, Liste rechts."""

    def __init__(self, session, cfg, category_id=None,
                 header_text=None, subtitle_text=None):
        w, h = theme.osd_size()
        bg = theme._images_dir()
        self._header = header_text or _("Filme")
        self._subtitle = subtitle_text or _("Video-on-Demand")
        self.skin = theme.mit_logo((
            '<screen name="SmartysVodList" position="0,0" size="%d,%d" '
            'backgroundColor="%s" flags="wfNoBorder">'
            '<ePixmap pixmap="%s/background.png" position="0,0" size="%d,%d" '
            'alphatest="off" zPosition="-1"/>'
            '<eLabel text="Smartys IPTV" position="%d,%d" size="%d,%d" '
            'font="Regular;%d" foregroundColor="%s" transparent="1" '
            'halign="left" valign="center" zPosition="2"/>'
            '<eLabel position="%d,%d" size="%d,%d" backgroundColor="%s" '
            'zPosition="2"/>'
            '<widget name="header" position="%d,%d" size="%d,%d" '
            'font="Regular;%d" foregroundColor="%s" transparent="1" '
            'halign="left" valign="center" zPosition="2"/>'
            '<widget name="subtitle" position="%d,%d" size="%d,%d" '
            'font="Regular;%d" foregroundColor="%s" transparent="1" '
            'halign="left" valign="center" zPosition="2"/>'
            # Poster (Cover) links
            '<widget name="poster" position="%d,%d" '
            'size="%d,%d" alphatest="blend" zPosition="2"/>'
            # Liste rechts
            '<widget name="list" position="%d,%d" size="%d,%d" '
            'render="Listbox" itemHeight="%d" scrollbarMode="showOnDemand" '
            'foregroundColor="%s" foregroundColorSelected="%s" '
            'backgroundColor="%s" backgroundColorSelected="%s" '
            'transparent="1" zPosition="2"/>'
            '<widget name="status" position="%d,%d" size="%d,%d" '
            'font="Regular;%d" foregroundColor="%s" transparent="1" '
            'halign="left" valign="center" zPosition="2"/>'
            '</screen>' % (
                w, h, theme.BG,
                bg, w, h,
                theme.scale(48), theme.scale_y(40), theme.scale(500),
                theme.scale_y(56), theme.font(28), theme.GOLD,
                theme.scale(48), theme.scale_y(158), theme.scale(200),
                theme.scale_y(3), theme.GOLD,
                theme.scale(48), theme.scale_y(96), theme.scale(1100),
                theme.scale_y(34), theme.font(22), theme.TEXT,
                theme.scale(48), theme.scale_y(132), theme.scale(1100),
                theme.scale_y(20), theme.font(14), theme.MUTED,
                # poster
                theme.scale(60), theme.scale_y(180), theme.scale(200),
                theme.scale_y(300),
                # liste
                theme.scale(300), theme.scale_y(180), theme.scale(920),
                theme.scale_y(400), theme.scale(38),
                theme.TEXT, theme.GOLD, theme.PANEL, theme.SELECT_BG,
                # status
                theme.scale(48), theme.scale_y(600), theme.scale(1184),
                theme.scale_y(30), theme.font(15), theme.MUTED,
            )
        ))
        Screen.__init__(self, session)
        self.session = session
        self.cfg = cfg
        self.category_id = category_id

        self.api = self._build_api()

        self["header"] = Label(_(self._header))
        self["subtitle"] = Label(_(self._subtitle))
        self["list"] = MenuList([])
        self["status"] = Label(_(""))
        self["poster"] = Pixmap()

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.on_select,
                "cancel": self.close,
            },
        )
        self["list"].onSelectionChanged.append(self._on_selection_changed)
        # Das Cover kommt aus dem Lader-Thread (picon); ein kurzer Timer
        # zeigt es, sobald es abgelegt ist (bis zu 10 s nachsehen).
        self._cover_key = None
        self._cover_ticks = 0
        self._cover_timer = eTimer()
        try:
            self._cover_timer.callback.append(self._cover_zeigen)
        except Exception:
            self._cover_timer.timeout.connect(self._cover_zeigen)
        self.onClose.append(self._cover_stopp)
        self.onLayoutFinish.append(self._load)

    def _build_api(self):
        providers = self.cfg.providers()
        if not providers:
            return None
        p = providers[0]
        return XtreamApi(Credentials(p["server_url"], p["username"], p["password"]))

    def _load(self):
        if not self.api:
            self["list"].setList([(_("Nicht verbunden"), None)])
            return
        try:
            movies = self.api.vod_streams(self.category_id)
        except Exception:
            movies = None
        if isinstance(movies, list) and movies:
            self.api.list_cache_put("vod_streams", movies, self.category_id)
        else:
            movies = self.api.list_cache_get("vod_streams", self.category_id)
            if movies:
                self["status"].setText(_("Backend blockt — Filme aus lokalem Speicher"))
            else:
                movies = []
        self["list"].setList(
            [(m.get("name", "?"), m) for m in movies])
        self["status"].setText(_("%d Filme") % len(movies))
        self._on_selection_changed()

    def _on_selection_changed(self):
        """Fordert das Poster des markierten Films an (ohne zu blockieren)."""
        sel = self["list"].getCurrent()
        if not sel or not sel[1]:
            self["poster"].hide()
            return
        item = sel[1]
        cover = item.get("stream_icon", "") or ""
        if not cover:
            self["poster"].hide()
            return
        key = "vod_%s" % item.get("stream_id")
        path = picon.logo_path(key)
        if os.path.exists(path):
            self._cover_setzen(path)
            return
        # Noch nicht im Cache: im Hintergrund laden lassen und spaeter
        # anzeigen. Der Download lief bisher direkt hier und hielt dabei
        # die Bedienung an.
        self["poster"].hide()
        picon.request(cover, key, size=(theme.scale(200), theme.scale_y(300)))
        self._cover_key = key
        self._cover_ticks = 0
        self._cover_timer.start(400, True)

    def _cover_zeigen(self):
        """Zeigt das Cover, sobald der Lader-Thread es abgelegt hat."""
        key = self._cover_key
        if not key:
            return
        path = picon.logo_path(key)
        if os.path.exists(path):
            self._cover_key = None
            self._cover_setzen(path)
        elif self._cover_ticks < 25:  # bis zu 10 s warten
            self._cover_ticks += 1
            self._cover_timer.start(400, True)

    def _cover_setzen(self, path):
        try:
            pix = LoadPixmap(path)
            if pix is not None:
                self["poster"].instance.setPixmap(pix)
                self["poster"].show()
                return
        except Exception:
            pass
        self["poster"].hide()

    def _cover_stopp(self):
        self._cover_timer.stop()

    def on_select(self):
        sel = self["list"].getCurrent()
        if not sel or not sel[1]:
            return
        item = sel[1]
        stream_id = item.get("stream_id")
        name = item.get("name", "")
        stream_icon = item.get("stream_icon", "")
        from .voddetail import VodDetailScreen
        # Endung mitgeben: der Server liefert die Datei nur unter ihrer
        # echten Endung, sonst HTTP 551 und schwarzes Bild.
        ext = item.get("container_extension") if isinstance(item, dict) else None
        self.session.open(VodDetailScreen, self.api, stream_id, name,
                          stream_icon, ext)
