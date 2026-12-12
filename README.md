# Smartys IPTV — Enigma2-Plugin

IPTV-Player für Enigma2-Receiver (VU+, openATV), der eine Xtream-Code-Line direkt auf dem Receiver abspielt. Bedient wird alles mit der Fernbedienung.

## Funktionen

- **Live-TV:** Senderlisten nach Gruppen, Gruppen ein- und ausblenden, Favoriten, Sortierung, Vorschau im kleinen Fenster, „Jetzt / Danach“ unter der Liste, Programm-Übersicht über mehrere Sender.
- **Filme und Serien:** mit Covern, Beschreibungen und Trailer.
- **Suche:** über Sender, Filme und Serien, Eingabe per Fernbedienung oder vom Handy.
- **Timeshift und Aufnahme:** Pause als Aufnahme in einen Zwischenspeicher, Aufnahme per Taste, zeitgesteuerte Aufnahmen.
- **Line eingeben:** direkt auf dem Receiver (verschlüsselt gespeichert) oder per Pairing-Code aus dem Smartys-Panel.

## Installation

1. Installationsdatei `enigma2-plugin-extensions-smartysiptv_<Version>_all.ipk` von <https://player.smartys.tech> laden.
2. Auf den Receiver nach `/tmp` kopieren und `opkg install /tmp/<Datei>` ausführen.
3. Enigma2 neu starten.
4. Im Menü „Smartys IPTV“ öffnen und die Line eingeben.

Voraussetzungen: Enigma2 mit Python 3 (getestet mit openATV 7.6 und 8.1) sowie `ffmpeg`. `python3-cryptography` wird beim Installieren mitgeladen. Optional: `exteplayer3` und `serviceapp`, wenn die Wiedergabe über den externen Player laufen soll.

## Hinweise

- Das Plugin enthält keine Zugangsdaten. Eine auf dem Receiver eingegebene Line wird AES-256-verschlüsselt in `/etc/enigma2/smartysiptv.json` abgelegt und nicht an einen Server übertragen. Ein Pairing-Code holt die Line aus dem Smartys-Panel.
- Verbindungen bestehen zu: der angegebenen Line, `panel.smartys.tech` (Programmdaten, optional Pairing), `epg.vuplus-community.net` (freies Programm) und YouTube (Trailer).
- Die Eingabe vom Handy läuft über einen kleinen Server im Heimnetz, nur solange das Eingabefenster offen ist. Seine Adresse steht im QR-Code auf dem Fernseher und trägt ein Zugangswort, ohne das er nicht antwortet.
- Anbieter mit einem eigenen (selbstsignierten) Zertifikat: in den Einstellungen „Zertifikatsprüfung bei HTTPS-Lines“ ausschalten.
- Fehler und Abläufe des Players werden unter `/home/root/logs/smarty_debug.log` festgehalten, ohne Zugangsdaten.
- **Sprachen:** Die Texte richten sich nach der im Receiver eingestellten Sprache. Mitgeliefert sind Deutsch, Englisch, Spanisch, Französisch, Italienisch, Niederländisch, Polnisch, Portugiesisch, Türkisch, Ukrainisch und Arabisch. Fehlt ein Text in einer Sprache, erscheint die englische Fassung.

## Entwicklung

Quellcode: <https://github.com/smartonaut/smartys-iptv-enigma2>. Vor dem Veröffentlichen läuft der Code durch die Prüfungen, die auch die openATV-Plugin-Repos verwenden:

| Prüfung | Werkzeug | Einstellungen |
|---|---|---|
| Format, undefinierte Namen, unbenutzte Importe | Ruff | `pyproject.toml` |
| Hinweise zum Aufbau | Pylint | `.pylintrc` |

Beide laufen bei jedem Übertragen in das Repository automatisch (`.github/workflows`).

## Lizenz

MIT — siehe [LICENSE](LICENSE). Der QR-Code-Generator `plugin/qrgen.py` stammt von Project Nayuki (MIT-Lizenz).
