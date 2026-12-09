# Changelog

## 0.5.20 — 09.12.2026

### Neu
- **Einstellungen → IPs:** zeigt jetzt **LAN-IP** (Interface mit Default-Route) und **Externe IP (WAN)** — die externe lädt non-blocking im Hintergrund (Thread + eTimer-Poll), OK auf der Zeile lädt sie neu. Grundlage für Fern-Fernwartung und Diagnose.

## 0.5.19 — 09.12.2026

### Neu
- **Last-Good-Liste:** jede einmal sauber geladene Senderliste (Kategorien von Live TV, Filme, Serien sowie die Inhalte je Kategorie) wird dauerhaft in `/etc/enigma2/.smartysiptv-listcache.json` gespeichert — je Line-Account getrennt (Liste teilen sich Lines desselben Hosters nicht: jede Line hat ihre eigene Kopie).
- Bei Backend-Fehlern (Gate, Database-Error) nutzt die App automatisch die letzte gute Liste und zeigt in der Statuszeile "Backend blockt — Liste aus lokalem Speicher (Zeitstempel)". Der Stream selbst läuft dann direkt über die Origin-IP (siehe `/etc/hosts`-Trick).
- Filme- und Serien-Screens brechen nicht mehr mit Fehler-Eintrag, sondern zeigen leer weiter, bis der Backend wieder liefert.

## 0.5.18 — 09.12.2026

### Neu
- **"Line aktualisieren" in den Einstellungen:** testet die Line-Verbindung (Auth der ersten Line) und zeigt das Ergebnis in der Statuszeile.
- **Verständliche Fehlermeldungen statt Hoster-Fachtext:** Backend-Fehler wie "There is an Database Error" werden jetzt als "Line konnte nicht geladen werden — wahrscheinlicher Provider-Block" gemeldet; abgewiesene Zugänge (407/512/884) als "Line-Zugang abgelehnt (HTTP ...) — wahrscheinlicher Provider-Block"; Netzprobleme als "Line nicht erreichbar — prüfe Internet oder Server".

## 0.5.17 — 09.12.2026

### Neu
- **Live-TV-Crash bei Gate-/Backend-Fehlern gefixt:** Fehlschlagende Line-APIs antworten mit HTTP 200 und dem Objekt `{"error": ..., "status": false}` statt einer Liste; das Objekt landete in der Kategorie-Sortierung und riss Enigma2 mit (`'str' object has no attribute 'get'`, Crash beim Öffnen von Live-TV). `api.py` erkennt solche Antworten jetzt und wirft `ApiError`; der Kategorie-Screen zeigt stattdessen einen Fehlereintrag in der Liste.

## 0.5.16 — 06.12.2026

- **Infobar wie webOS/Tizen:** halbtransparentes dunkelblaues OSD über die
  volle Bildschirmbreite, Senderlogo links, Uhrzeit/Auflösung rechts, EPG und
  goldener Fortschrittsbalken; Auto-Hide nach 5 Sekunden.
- **EPG-Backup-Kette:** Provider-EPG → `panel.smartys.tech/epg/DE.xml` →
  Rytec. Das Panel-XML wird gestreamt geparst, ohne die große Datei im RAM zu
  halten. Vorhandener 24-h-Cache bleibt erhalten.
- **Cache leeren:** neuer Einstellungspunkt „Cache & Logos leeren“ löscht
  ausschließlich EPG-/Logo-Cache und lädt das EPG neu. Line, Player-ID,
  Favoriten und Aufnahmen bleiben unverändert.

## 0.5.15 — 05.12.2026

- **Kanalnamen-Bereinigung (`clean_display_title`):**
  Entfernt führende internationale Länder-Tags und Kürzel (`[DE]`, `|TR|`, `DE -`, `UK :`, etc.)
  in der Kanalliste und im Infobar-Player, sodass die Namen sauber und einheitlich dargestellt werden.
- **Infobar-Timer:**
  Auto-Hide der Infobar beim Umschalten/Einblenden einheitlich auf 5 Sekunden gesetzt.

## 0.5.14 — 21.11.2026

Suche per Fernbedienung, QR-Eingabe.

- **0.5.14**: Suche — Bildschirmtastatur nur noch auf GRUEN (vorher sprang die
  Tastatur bei jedem Zeichen auf); im Line-Eingeben zwei QR-Codes mit
  Beschriftung.
- **0.5.13**: QR-Codes (Handy-Eingabe) sind beschriftet — einer für LAN, einer
  fuer VPN, damit klar ist, welcher im WLAN funktioniert.
- **0.5.12**: QR-Code und Handy-Eingabe auch beim Line-Eingeben (bisher nur im
  Unlock-Screen) — Line lokal eintippen oder per Handy-Formular senden.
- **0.5.11**: Suche filtert auch Filme und Serien nach den eingeblendeten
  Gruppen (vorher nur Live-TV).
- **0.5.10**: Suche stuerzt beim Oeffnen nicht mehr ab.
- **0.5.9**: Suche per Fernbedienung, nur innerhalb der eingeblendeten Gruppen.
- **0.5.7**: ROT/GRUEN verschiebt sichtbar — innerhalb der Sektion.
- **0.5.6**: Cursor bleibt an der POSITION, nicht am Gruppennamen.
- **0.5.5**: Gruppenverwaltung — alle aus, einzeln zurueck, Cursor bleibt
  stehen.
- Zwischenversionen **0.5.0–0.5.4** waren Zwischenbauten derselben Linie
  (Gruppenverwaltung, Suche) ohne eigene Commits.

## 0.4.3 – 0.4.7 — 21.11.2026

- **0.4.7**: zwei QR-Codes auf dem Unlock-Screen — einer fuer LAN, einer fuer
  VPN.
- **0.4.5/0.4.6**: Handy-Eingabe zeigt LAN- und VPN-Adresse; EPG bleibt im
  Klartext-Weg erhalten (`epg_url` fehlte im Config-Zweig).
- **0.4.4**: Handy-Eingabe zeigte auf die VPN-Adresse statt ins LAN
  (`lan_ip()` laeuft jetzt ueber die echte LAN-Schnittstelle, nicht ueber die
  Route zu 8.8.8.8).
- **0.4.3**: Unlock-Screen entsperrt nicht mehr bei jedem Tastendruck (PBKDF2
  310k lief pro Zeichen und blockierte die Fernbedienung) — nur noch GRUEN oder
  Handy-Weg.

## 0.4.2 — 29.10.2026

**Netzwerk-Merkmale vollständig im Fingerprint.** Bisher zählte nur die erste
Schnittstelle. Jetzt gehen ALLE fest verbauten Interfaces ein (LAN und WLAN,
je als `nic:<name>=<mac>`, alphabetisch), dazu `vumodel` und `version` aus
`/proc/stb/info` — VU+-Boxen haben weder `boxtype` noch `sn`, ihnen fehlte
bisher jedes Modell-Merkmal.

Ausgeschlossen bleiben virtuelle Netze (tun/tap/docker/veth/bridge) sowie
USB-Adapter: ein WLAN-Stick oder eine Dock-NIC ist Zubehör und darf keine
Identität tragen, sonst ändert sich die Player-ID beim Abziehen. Gibt es keine
eingebaute Schnittstelle, zählen ersatzweise alle.

Gespeicherte Player-IDs bleiben unangetastet.


Alle nennenswerten Änderungen am Smartys-IPTV-Enigma2-Plugin werden hier
dokumentiert. Format orientiert an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/)
und [Semantic Versioning](https://semver.org/lang/de/).

## [0.4.1] — 2026-10-29

### Neu

- **Stabile Player-ID über Neuinstallation, GELB-Reset und Reflash hinweg.**
  Bisher würfelte jeder Erststart eine neue Zufalls-ID; ein Reinstall oder
  Image-Flash erzeugte damit einen neuen Panel-Player, und die zugewiesene
  Line (per AAD an die alte ID gebunden) war weg — der Nutzer musste alles
  neu einrichten.
  - Neue Player leiten die ID **deterministisch** aus der Hardware ab:
    `SHA-256(namespace | boxtype | sn | chipset | board_revision | NIC-MAC)`
    → 6 Bytes im MAC-Format mit lokal-administriertem Bit (`02:..`).
    Die echte Hardware-MAC wird **nicht** verwendet und ist aus der ID nicht
    zurückrechenbar.
  - Zusätzlich wird die Identität (ID + Pairing-Passwort) in einen Spiegel
    geschrieben (`/media/hdd/.smartysiptv-identity.json`, dann
    `/etc/enigma2/.smartysiptv-identity.json`), der einen Image-Flash
    überlebt. Reihenfolge: JSON → Spiegel → Hardware-Ableitung.
  - **Bestehende Player-IDs werden nie angefasst** — kein Umbenennen, keine
    Migration, kein Neu-Würfeln. Ein Spiegel mit fremder ID wird niemals
    überschrieben.
  - `reset()` (GELB „Pairing löschen") behält ID und Pairing-Passwort und
    entfernt nur Lines, Session und EPG-Cache.

## [0.1.0] — 2026-10-10 (Alpha)

Erste veröffentlichte Version als `.ipk` (Architecture: all) für Enigma2-Boxen
(OpenATV, OpenPLi, OpenViX, BlackHole, VTi, OpenVision, PurE2 u. a.).

Download: `https://player.smartys.tech/download/enigma2`

### Neu

- **Live-TV** mit Kanalliste, Senderlogos (Picons) und Kategorie-/Unterkategorie-Navigation.
- **Vollbild-Player** mit EPG-Infobar: Sendername, EPG-Titel mit Sendezeit
  (`HH:MM–HH:MM`), Fortschrittsbalken, Uhrzeit, Videoformat/Auflösung und
  Programm-Logo. Auto-Hide nach 6 s, Umschalten per OK.
- **Filme (VOD)**: Cover-Liste (Poster links) + Film-Detailseite mit großem
  Cover, Titel, Metadaten (Jahr · Dauer · IMDb · Genre) und großer Beschreibung.
- **Serien**: Cover-Liste + Serien-Detailseite (Cover, Beschreibung, Metadaten)
  + Episoden-Liste (Staffel/Episode).
- **Trailer**: Wiedergabe von YouTube-Trailern (per `yt-dlp` als gemergte
  H.264/AAC-MP4 geladen, exteplayer3 spielt lokal ab).
- **Aufnahme**: ROT-Taste im Player, Abfrage „endlos vs. bis Sendungsende",
  Timer-Aufnahmen (persistent über Neustart).
- **Timeshift**: Live-TV pausieren (ffmpeg-Puffer auf Festplatte).
- **Umschalt-Schutz**: Bestätigungs-Abfrage bei laufender Aufnahme (Line erlaubt
  meist nur eine Verbindung), abschaltbar.
- **Einstellungsmenü**: Aufnahme-Verzeichnis, Timeshift, Umschalt-Schutz.
- **Pairing**: Player-ID + Passwort (Anbindung an panel.smartys.tech).

### Technik / Fixes

- Plugin-Registrierung auf openATV 7.6 stabilisiert (kein zweiter
  `Plugins()`-Einstiegspunkt in `__init__.py`).
- Cover-Pipeline: Bilder mit korrekter Endung + Skalierung auf Widget-Größe
  (`ffmpeg -vf scale`), `LoadPixmap` lädt JPEG und PNG.
- Skin läuft in allen OSD-Auflösungen (720p/1080p/4K).

---

## [0.4.0] — 2026-10-25 (Beta)

Download: `https://player.smartys.tech/download/enigma2`

### Neu

- **Sortierung der Senderliste (BLAU)**: `original` → `az` → `za` →
  `fav_first` im Kreis, gespeichert als `sort_mode`. Der Cursor bleibt auf
  demselben Sender stehen, Favoriten-Sternchen werden beim Sortieren
  ignoriert.
- **Gruppen ausblenden (GELB)** in der Kategorienliste, BLAU holt alle
  zurück. Gilt **getrennt für Live-TV, Filme und Serien** — ausgeblendete
  Gruppen hängen als `- Name` am Listenende, damit man sie wiederfindet.
- **Aufnahmeverzeichnis frei wählbar** (Einstellungen): Ordner-Browser mit
  Schreibtest und Anzeige des freien Platzes. BLAU legt einen neuen Ordner an.
- **EPG-Übersicht aller Sender** (Timer-Aufnahmen → GELB): flache Liste
  `Zeit · Sender · Sendung`, OK merkt vor, BLAU merkt **wöchentlich** vor,
  GRÜN/GELB blättert durch die Tage. Die Daten kommen aus dem EPG-Cache, ohne
  Netzabruf — so ist die Liste sofort da.
- **Wiederkehrende Aufnahmen**: täglich, werktags (Mo–Fr) oder wöchentlich;
  der Scheduler legt nach dem Lauf selbst den nächsten Termin an.

### Behoben

- **Filme blieben schwarz**: Die Wiedergabe forderte hart `.mp4` an, auch
  wenn der Film als MKV vorliegt. Der Server antwortet dann mit HTTP 551.
  Die echte `container_extension` aus der API wird jetzt durchgereicht.
- **Timer-Aufnahmen liefen nur bei geöffnetem Plugin**: Der Scheduler hängt
  jetzt an Autostart und Sessionstart. Verifiziert: Box neu gestartet,
  Plugin nie geöffnet, Aufnahme lief (40 MB). Läuft damit auch, während
  normales Sat-TV über den Tuner läuft.
- **Ausblenden wirkte in allen Bereichen gleichzeitig**: Ein gemeinsamer
  Config-Schlüssel führte dazu, dass 99 ausgeblendete Live-Gruppen auch die
  Film- und Serienliste leerten. Jetzt `hidden_categories_live|vod|series`
  mit Migration des Altbestands.

### Warnung vor Aufnahmen

Vor jeder Aufnahme erscheint ein Hinweis zur Verbindungszahl der Line
(`max_connections` aus der API). Bei einer Verbindung: „Während der Aufnahme
belegt sie diese — du kannst in dieser Zeit keinen anderen IPTV-Sender
schauen." Bei mehreren Verbindungen passt sich der Text an. Der Wert wird
einmal geholt und behalten, weil der Server wiederholte Abfragen drosselt.

### EPG-Cache

Der Rytec-Cache umfasst jetzt **549 Sender mit rund 127.000 Sendungen**
(sechs Länderquellen: DE, AT, CH, NL, UK, 6 MB, etwa 7 Tage voraus). Er wird
beim Plugin-Start im Hintergrund aufgebaut. Der Namensabgleich arbeitet nur
an Wortgrenzen — lieber kein Treffer als eine falsche Sendung.

### Technik

- Diagnose-Log `/tmp/smartysiptv_timer.log` für den Aufnahme-Scheduler.
  Bisher wurden Fehler dort still geschluckt, ein Fehlschlag war unsichtbar.
- Neue Module: `epgoverview.py`, `recdir.py`.

---

## [0.3.0] — 2026-10-12 (Beta)

Download: `https://player.smartys.tech/download/enigma2`

### Neu

- **Handy-Passworteingabe**: QR-Code im Entsperren-Screen scannen → Passwort
  übers Handy (gleiches WLAN) eingeben statt Fernbedienung. Lokaler Web-Server
  (Python-Stdlib, Port 8080) läuft nur, solange der Screen offen ist.
- **Pairing löschen (GELB-Taste)**: löscht Line + Pairing + Panel-Eintrag +
  EPG-Cache komplett (mit Warnung). Panel-Route `/api/v1/player/delete`.
- **Entsperren-Fix**: grüne Taste im Passwort-Feld übernimmt das Passwort und
  entsperrt automatisch (kein doppelter Tastendruck mehr).
- QR-Code im Pairing-Screen skaliert korrekt auf alle OSD-Auflösungen.

### Technik

- Generische QR-Route `/qrdata` im Panel (die Box hat kein QR-Modul).
- `unlock_web.py`: lokaler Web-Server (nur `http.server` + `threading`).

---

## [Unreleased]

- exteplayer3 als eigenständiges Binary für ARM/MIPS (Cross-Compile) — bis dahin
  nutzt das Plugin den systemeigenen Player (serviceapp/GStreamer).
