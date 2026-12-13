# -*- coding: utf-8 -*-
"""Smartys IPTV — Auswahl, welche Bouquets und Sender des eigenen Empfangs
im Player erscheinen.

Zwei Ebenen, beide nur mit sichtbaren Tasten:
  Bouquets   GELB = ein/aus · OK = Sender dieses Bouquets zeigen ·
             BLAU = alle ein oder aus · GRÜN = alles übernehmen
  Sender     GELB = ein/aus · BLAU = alle ein oder aus · OK/EXIT = zurück
"""

from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList

from . import _
from .config import Config
from . import dvb
from . import theme


def zeile(markiert, name):
    """Eine Listenzeile: Kennwort und Name (ohne Sonderzeichen, die die Box
    nicht hat)."""
    return "%s   %s" % (_("Ein") if markiert else _("Aus"), name)


class DvbWahlScreen(Screen):
    def __init__(self, session):
        self.skin = theme.build_skin(
            "SmartysDvbWahl", logo=True, list_h=436,
            tasten=[(theme.TASTE_GELB, "GELB", _("Ein/aus")),
                    (theme.TASTE_BLAU, "BLAU", _("Alle")),
                    (theme.TASTE_GRUEN, "GRÜN", _("Alles übernehmen")),
                    (None, "EXIT", _("Zurück"))])
        Screen.__init__(self, session)
        self.session = session
        self.cfg = Config().load()

        self._bouquets = dvb.bouquets()
        try:
            # Notiert, was die Box gelesen hat (fuer die Fehlersuche auf
            # Anfrage; ein Ziel, eine Zeile).
            from . import diag
            diag.log("Eigener Empfang: %s | gewaehlt: %s | aus: %d"
                     % ([(b["name"], len(self._sender(b))) for b in self._bouquets],
                        dvb.auswahl(self.cfg)[0], len(dvb.auswahl(self.cfg)[1])))
        except Exception:
            pass
        self._kanon = {}       # Bouquet-Schluessel -> Sender
        self._ebene = 0        # 0 = Bouquets, 1 = Sender eines Bouquets
        self._bouquet = None   # der offen gezeigte Bouquet (Ebene 1)

        self["header"] = Label(_("Eigener Empfang"))
        self["subtitle"] = Label(_("Sender des Empfängers für den Player wählen"))
        self["list"] = MenuList([])
        self["status"] = Label(_(""))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.ok,
                "cancel": self.zurueck,
                "yellow": self.umschalten,
                "blue": self.alle,
                "green": self.alle_uebernehmen,
            },
        )
        self._fuellen()

    # --- Lesen und Schreiben -------------------------------------------------

    def _sender(self, bouquet):
        """Die Sender eines Bouquets, einmal gelesen und gemerkt."""
        if bouquet["key"] not in self._kanon:
            self._kanon[bouquet["key"]] = dvb.sender(bouquet["ref"])
        return self._kanon[bouquet["key"]]

    def _gewaehlt(self):
        return set(dvb.auswahl(self.cfg)[0])

    def _aus(self):
        return set(dvb.auswahl(self.cfg)[1])

    def _speichern(self, gewaehlt, aus):
        """Merkt die Wahl dauerhaft in den Einstellungen."""
        reihenfolge = [b["key"] for b in self._bouquets if b["key"] in gewaehlt]
        self.cfg.set(dvb.SCHLUESSEL, reihenfolge)
        self.cfg.set(dvb.AUSGESCHLOSSEN, sorted(aus))
        self.cfg.save()

    # --- Aufbau der Liste ---------------------------------------------------

    def _fuellen(self):
        """Baut die Zeilen der offenen Ebene und laesst die Marke stehen."""
        try:
            pos = self["list"].getCurrentIndex()
        except Exception:
            pos = 0
        if self._ebene == 1 and self._bouquet is not None:
            aus = self._aus()
            sender = self._sender(self._bouquet)
            zeilen = [(zeile(s["ref"] not in aus, s["name"]), s["ref"])
                      for s in sender]
            self["header"].setText(_("Eigener Empfang — %s") % self._bouquet["name"])
            self["subtitle"].setText(_("OK oder EXIT = zurück zu den Bouquets"))
            drin = sum(1 for s in sender if s["ref"] not in aus)
            self["status"].setText(_("%d von %d Sendern übernommen") % (drin, len(zeilen)))
        else:
            gewaehlt = self._gewaehlt()
            zeilen = [(zeile(b["key"] in gewaehlt, "%s  (%d Sender)" % (b["name"], len(self._sender(b)))), b["key"])
                      for b in self._bouquets]
            self["header"].setText(_("Eigener Empfang"))
            self["subtitle"].setText(_("OK = Sender dieses Bouquets zeigen"))
            if zeilen:
                self["status"].setText(_("%d von %d Bouquets übernommen") % (len(gewaehlt), len(zeilen)))
            else:
                self["status"].setText(_("Keine Senderliste auf der Box gefunden"))
        self["list"].setList(zeilen)
        try:
            if zeilen:
                self["list"].moveToIndex(min(pos, len(zeilen) - 1))
        except Exception:
            pass

    # --- Tasten ---------------------------------------------------------------

    def umschalten(self):
        """GELB: die markierte Zeile ein- oder ausschalten."""
        wahl = self["list"].getCurrent()
        if not wahl or not wahl[1]:
            return
        schluessel = wahl[1]
        if self._ebene == 1:
            aus = self._aus()
            if schluessel in aus:
                aus.discard(schluessel)
            else:
                aus.add(schluessel)
            self._speichern(self._gewaehlt(), aus)
        else:
            gewaehlt = self._gewaehlt()
            if schluessel in gewaehlt:
                gewaehlt.discard(schluessel)
            else:
                gewaehlt.add(schluessel)
            self._speichern(gewaehlt, self._aus())
        self._fuellen()

    def alle(self):
        """BLAU: auf der offenen Ebene alles einschalten — oder, wenn schon
        alles an ist, alles ausschalten."""
        if self._ebene == 1 and self._bouquet is not None:
            aus = self._aus()
            alle_aus = all(s["ref"] in aus for s in self._sender(self._bouquet))
            for s in self._sender(self._bouquet):
                if alle_aus:
                    aus.discard(s["ref"])
                else:
                    aus.add(s["ref"])
            self._speichern(self._gewaehlt(), aus)
        else:
            gewaehlt = self._gewaehlt()
            if self._bouquets and len(gewaehlt) == len(self._bouquets):
                gewaehlt = set()
            else:
                gewaehlt = set(b["key"] for b in self._bouquets)
            self._speichern(gewaehlt, self._aus())
        self._fuellen()

    def alle_uebernehmen(self):
        """GRÜN: mit einem Klick alles — jedes Bouquet, jeder Sender."""
        self._speichern(set(b["key"] for b in self._bouquets), set())
        self._ebene = 0
        self._bouquet = None
        self._fuellen()

    def ok(self):
        """OK: im Bouquet die Sender zeigen; in der Senderliste zurück."""
        if self._ebene == 1:
            self.zurueck()
            return
        wahl = self["list"].getCurrent()
        if not wahl or not wahl[1]:
            return
        bouquet = [b for b in self._bouquets if b["key"] == wahl[1]]
        if not bouquet:
            return
        self._bouquet = bouquet[0]
        self._ebene = 1
        self._fuellen()

    def zurueck(self):
        """EXIT: aus der Senderliste zurück zu den Bouquets, dort schließen."""
        if self._ebene == 1:
            self._ebene = 0
            self._bouquet = None
            self._fuellen()
            return
        self.close()
