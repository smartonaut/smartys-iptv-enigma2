# -*- coding: utf-8 -*-
"""Smartys IPTV — zentrale Diagnose-Ausgabe.

Haengt Zeilen mit Zeitstempel an das Diagnose-Log der Box. Der Enigma2-
Stdout landet sonst nirgends, und ohne Log bleibt eine Fehler suche beim
Kunden blind. Die Aufrufer melden nur Zustaende, niemals Zugangsdaten.
"""

import io
import time

LOG_FILE = "/home/root/logs/smarty_debug.log"


def log(text):
    """Schreibt eine Zeile ins Diagnose-Log.

    Ein Fehler beim Schreiben (Ordner fehlt, Platte voll) darf das Plugin
    nie anhalten; er bleibt deshalb ohne Meldung.
    """
    try:
        with io.open(LOG_FILE, "a", encoding="utf-8", errors="replace") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except Exception:
        pass
