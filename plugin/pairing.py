# -*- coding: utf-8 -*-
"""Smartys IPTV — Pairing-Screen.

Zeigt die generierte Player-ID (MAC) + Pairing-Passwort AN (die trägt der
Nutzer im Panel ein) und holt per 'Verbinden' die Provider-Credentials.

Zusätzlich (0.5.41): Die eigene Wiedergabeliste (M3U) kommt ohne Line und ohne
Panel direkt auf die Box. Der Bildschirm nennt den Ordner darauf und öffnet
eine Hochladen-Seite im Browser (PC oder Handy), solange er offen ist.
"""

from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap
from Tools.LoadPixmap import LoadPixmap
from enigma import eTimer

from . import _
from .config import Config
from .api import (pair_with_panel, providers_to_credentials, ApiError,
                  delete_player_remote)
from . import theme
from . import playlist
from . import unlock_web
from . import qr as qr_mod


def details_text(pid, pw, ordner_pfad, url):
    """Der erklaerende Text des Bildschirms (ohne GUI, damit pruefbar)."""
    return _(
        "Player-ID:  %s\n"
        "Passwort:   %s\n"
        "\n"
        "1. QR-Code links mit dem Handy scannen\n"
        "   (oder panel.smartys.tech im Browser öffnen)\n"
        "2. Playlist zuweisen\n"
        "3. Hier ROT (Verbinden) drücken\n"
        "GELB = Pairing löschen    GRÜN = Schließen\n"
        "\n"
        "Eigene Wiedergabeliste (M3U) — ohne Line, ohne Panel:\n"
        "Ordner auf der Box:  %s\n"
        "Vom PC oder Handy hochladen (QR-Code rechts):  %s"
    ) % (pid, pw, ordner_pfad or _("nicht anlegbar"),
         url or _("Seite ist nur erreichbar, solange dieser Bildschirm offen ist"))


class PairingScreen(Screen):
    def __init__(self, session):
        self.skin = theme.build_skin(
            "SmartysPairing", list_h=330, liste=False,
            extra_widgets=(
                '<widget name="details" position="%d,%d" size="%d,%d" '
                'font="Regular;%d" foregroundColor="%s" valign="top" '
                'transparent="1" zPosition="2" />'
                % (theme.scale(48), theme.scale_y(162), theme.scale(1184),
                   theme.scale_y(330), theme.font(19), theme.TEXT)
                +
                '<widget name="qr" position="%d,%d" size="%d,%d" '
                'scale="1" zPosition="3" transparent="1" alphatest="blend" />'
                % (theme.scale(48), theme.scale_y(488), theme.scale(200),
                   theme.scale_y(200))
                +
                '<widget name="qr2" position="%d,%d" size="%d,%d" '
                'scale="1" zPosition="3" transparent="1" alphatest="blend" />'
                % (theme.scale(280), theme.scale_y(488), theme.scale(200),
                   theme.scale_y(200))
                +
                '<widget name="qr_text" position="%d,%d" size="%d,%d" '
                'font="Regular;%d" foregroundColor="%s" valign="center" '
                'transparent="1" zPosition="2" />'
                % (theme.scale(504), theme.scale_y(488), theme.scale(728),
                   theme.scale_y(200), theme.font(19), theme.TEXT)
            ),
        )
        Screen.__init__(self, session)
        self.session = session
        self.cfg = Config().load()

        # Einmalig generieren (identisch zur Desktop/Android-App)
        self.pid = self.cfg.player_id()
        self.pw = self.cfg.pairing_pw()

        # Hochladen-Seite für die eigene Wiedergabeliste: läuft nur, solange
        # dieser Bildschirm offen ist (siehe unlock_web). Das Ergebnis landet
        # im Server-Faden; ein Timer bringt es auf den Bildschirm.
        self._upload_ergebnis = None
        self._upload_urls = []
        try:
            unlock_web.start(
                None, upload=self._m3u_empfangen, nur_upload=True,
                title=_("Wiedergabeliste hochladen"),
                hint=_("Eigene M3U-Datei auswählen und hochladen — sie erscheint "
                       "dann im Hauptmenü unter „Wiedergabeliste“ und ist ohne "
                       "Line und ohne Panel nutzbar."))
            self._upload_urls = unlock_web.urls()
        except Exception:
            self._upload_urls = []
        upload_url = self._upload_urls[0][1] if self._upload_urls else ""

        self["header"] = Label(_("Pairing"))
        self["subtitle"] = Label(_("Mit dem Panel verbinden — oder eigene Wiedergabeliste hochladen"))
        self["details"] = Label(details_text(self.pid, self.pw, playlist.ordner(), upload_url))
        self["qr"] = Pixmap()
        self["qr2"] = Pixmap()
        self["qr_text"] = Label(_(
            "Links: Pairing mit dem Smartys-Kundenbereich\n"
            "Rechts: eigene Wiedergabeliste hochladen\n"
            "(QR-Code mit dem Handy scannen oder Adresse eingeben)"))
        self["status"] = Label(
            _("Verbunden") if self.cfg.providers() else _("Nicht verbunden"))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.connect,
                "cancel": self.close,
                "red": self.connect,
                "green": self.close,
                "yellow": self.delete_pairing,
            },
        )
        self.onLayoutFinish.append(self._load_qr)
        self.onClose.append(self._ende)

        # Bringt das Ergebnis eines Hochladens auf den Bildschirm (Hauptfaden).
        self._upload_timer = eTimer()
        try:
            self._upload_timer.callback.append(self._upload_anzeigen)
        except Exception:
            pass
        try:
            self._upload_timer.start(1000)
        except Exception:
            pass

    def _ende(self):
        """Beim Schließen: Hochladen-Seite stoppen, Timer beenden."""
        try:
            self._upload_timer.stop()
        except Exception:
            pass
        try:
            unlock_web.stop()
        except Exception:
            pass

    def _m3u_empfangen(self, dateiname, text):
        """Aufruf aus dem Server-Faden: Datei im Ordner ablegen, Ergebnis merken."""
        self._upload_ergebnis = playlist.speichern(dateiname, text)
        return self._upload_ergebnis

    def _upload_anzeigen(self):
        """Timer-Aufruf (darf nie eine Ausnahme auslösen): Ergebnis des
        Hochladens in die Statuszeile setzen."""
        try:
            ergebnis = self._upload_ergebnis
            if not ergebnis:
                return
            self._upload_ergebnis = None
            ok, meldung = ergebnis
            self["status"].setText((_("Hochgeladen: %s") if ok else _("Nicht gespeichert: %s")) % meldung)
        except Exception:
            pass

    def _load_qr(self):
        """Lädt die QR-Bilder: links die Pairing-Seite des Panels, rechts die
        Hochladen-Seite der Box."""
        import threading
        import subprocess
        from urllib.parse import quote
        url = "https://panel.smartys.tech/qr?mac=%s&pw=%s" % (
            quote(self.pid), quote(self.pw))
        path = "/tmp/smartys_qr.png"
        # None = lädt noch, "" = Fehler, Pfad = fertig
        self._qr_path = None
        self._qr2_path = ""

        def fetch():
            try:
                subprocess.run(
                    ["wget", "-q", "-O", path, url], check=True, timeout=20)
                self._qr_path = path
            except Exception:
                self._qr_path = ""

        threading.Thread(target=fetch, daemon=True).start()

        # Der QR-Code der Hochladen-Seite entsteht auf der Box selbst.
        if self._upload_urls:
            try:
                if qr_mod.make_png(self._upload_urls[0][1],
                                   "/tmp/smartys_qr_upload.png", scale=6):
                    self._qr2_path = "/tmp/smartys_qr_upload.png"
            except Exception:
                self._qr2_path = ""
        self._zeige_qr("qr2", self._qr2_path)

        self._qr_poll_timer = eTimer()
        try:
            self._qr_poll_timer.callback.append(self._poll_qr)
        except Exception:
            self._qr_poll_timer.timeout.connect(self._poll_qr)
        self._qr_poll_timer.start(400, True)

    def _zeige_qr(self, feld, pfad):
        """Zeigt ein QR-PNG im Bild-Feld, wenn es da ist."""
        if not pfad:
            return
        try:
            pix = LoadPixmap(pfad)
            if pix:
                self[feld].instance.setPixmap(pix)
        except Exception:
            pass

    def _poll_qr(self):
        if self._qr_path is None:
            try:
                self._qr_poll_timer.start(400, True)
            except Exception:
                pass
            return
        self._zeige_qr("qr", self._qr_path)

    def connect(self):
        self["status"].setText(_("Verbinde mit panel.smartys.tech…"))
        try:
            payload = pair_with_panel(self.pid, self.pw)
        except ApiError as e:
            self["status"].setText(str(e))
            return

        if payload.get("encrypted"):
            # Panel-Spieler MIT Sicherheits-Passwort: Line kommt verschlüsselt.
            # Entschlüsselung passiert LOKAL — Nutzer-Passwort abfragen.
            if not payload.get("providers"):
                self["status"].setText(_("Keine Playlist zugewiesen"))
                return
            self["status"].setText(_(
                "Line verschlüsselt empfangen — Sicherheits-Passwort eingeben"))
            from .lineentry import UnlockScreen
            self.session.open(UnlockScreen, payload=payload)
            return

        # Alt-Format: Panel ohne Sicherheits-Passwort (Klartext, wie bisher).
        creds = providers_to_credentials(payload.get("providers") or [])
        if not creds:
            self["status"].setText(_("Keine Playlist zugewiesen"))
            return

        self.cfg.set_providers_legacy(creds)
        self["status"].setText(_("OK — %d Provider geladen") % len(creds))

    def delete_pairing(self):
        """GELB: Pairing + Line komplett löschen (mit Warnung)."""

        def _do_delete(answer):
            if answer is not True:
                return
            self["status"].setText(_("Lösche Pairing…"))
            try:
                delete_player_remote(self.pid, self.pw)
            except ApiError as e:
                self["status"].setText(str(e))
                return
            self.cfg.reset()
            self.pid = self.cfg.player_id()
            self.pw = self.cfg.pairing_pw()

            def _restart(answer):
                from enigma import quitMainloop
                quitMainloop(3)

            self.session.openWithCallback(
                _restart,
                MessageBox,
                _("Pairing gelöscht.\n\n"
                  "Line + Pairing sind entfernt.\n"
                  "Enigma2 wird jetzt neu gestartet."),
                MessageBox.TYPE_INFO,
            )

        self.session.openWithCallback(
            _do_delete,
            MessageBox,
            _("Pairing wirklich löschen?\n\n"
              "Das löscht deine Line und das Pairing mit dem Webpanel.\n"
              "Du musst dich danach neu registrieren."),
            MessageBox.TYPE_YESNO,
        )
