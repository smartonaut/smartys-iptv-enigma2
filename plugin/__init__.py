# -*- coding: utf-8 -*-
"""Uebersetzung der Bildschirmtexte des Smartys-IPTV-Plugins.

Enigma2 laedt diesen Ordner als Paket und ruft danach `plugin.py` auf. Hier
steht deshalb kein Einstiegspunkt (siehe plugin.py), nur die Uebersetzung.

Die Texte stehen im Quelltext deutsch. Fuer jede weitere Sprache liegt eine
Uebersetzung unter locale/<Sprache>/LC_MESSAGES/SmartysIPTV.mo. Fehlt die
Sprache oder ein einzelner Text darin, gilt die englische Fassung; fehlt auch
die, steht der deutsche Text.
"""
import gettext
import os

DOMAENE = "SmartysIPTV"

try:
    _BASIS = os.path.dirname(os.path.abspath(__file__))
except NameError:  # ohne __file__ (eingefrorenes Modul): der bekannte Ablageort
    _BASIS = "/usr/lib/enigma2/python/Plugins/Extensions/SmartysIPTV"
LOCALE = os.path.join(_BASIS, "locale")

_kataloge = {}
_puffer = {}
_zustand = {"sprache": None}


def _sprache():
    """Erste zwei Buchstaben der eingestellten Sprache, z. B. 'de' bei 'de_DE'.

    Wechselt die Sprache, werden Kataloge und Zwischenspeicher verworfen.
    """
    try:
        # Erst zur Laufzeit: Enigma2 stellt die Sprache erst im laufenden Image bereit.
        from Components.Language import language
        wert = language.getLanguage() or ""
        if not isinstance(wert, str):
            wert = ""
    except Exception:
        wert = ""
    if wert != _zustand["sprache"]:
        _kataloge.clear()
        _puffer.clear()
        _zustand["sprache"] = wert
    return wert[:2].lower()


def _katalog(sprache):
    """Uebersetzungen einer Sprache; None, wenn es keine gibt."""
    if sprache not in _kataloge:
        try:
            _kataloge[sprache] = gettext.translation(DOMAENE, LOCALE, languages=[sprache])
        except OSError:
            _kataloge[sprache] = None
    return _kataloge[sprache]


def _(text):
    """Uebersetzt einen deutschen Text in die eingestellte Sprache."""
    if not text:
        return text
    sprache = _sprache()
    if sprache in ("", "de"):
        return text
    if text not in _puffer:
        katalog = _katalog(sprache)
        englisch = _katalog("en")
        if katalog is None:
            katalog = englisch
        elif englisch is not None and katalog is not englisch:
            katalog.add_fallback(englisch)
        _puffer[text] = katalog.gettext(text) if katalog is not None else text
    return _puffer[text]
