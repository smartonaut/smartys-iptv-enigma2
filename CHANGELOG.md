# Changelog

## [0.5.46] — 28.12.2026

### Serien und Filme (Absturz behoben)
- Mit eingeschalteten „Sendern des Empfängers“ endete der Klick auf eine Serien-Folge in einem Softwarefehler der Box; nach drei solchen Fehlern startet der Receiver von selbst neu. Die Adresse der Folge wird jetzt wieder über die Anbieter-Line aufgelöst, wie bei Sendern ohne eigenen Empfang auch.
- Dasselbe galt für die Film-Adresse: Filme aus der Line laufen wieder, auch wenn zusätzlich die Sender des Empfängers eingeschaltet sind.

## [0.5.45] — 17.12.2026

### Logo
- Das Smartys-Logo steht jetzt oben rechts auf jeder Bildschirmseite — bisher stand es oben links neben dem Titel.
- Der Titel beginnt dadurch wieder am linken Rand; die Uhr in der Senderliste rückt ein Stück nach links, damit sie dem Logo nicht in die Quere kommt.
- Das Logo sitzt ausschließlich in der Bedienoberfläche. Im Videobild (Wiedergabe) erscheint es nicht.
- Auch die Bildschirme, die ihr Layout selbst zusammenstellen (Filme, Filme-Detail, Serien, Staffeln, Folgen, Suche, Line-Eingabe, Entsperren), tragen das Logo jetzt oben rechts.

## [0.5.44] — 13.12.2026

Erste veröffentlichte Fassung seit 0.5.40. Sie enthält alle Änderungen der
Fassungen 0.5.41 bis 0.5.44.

### Eigener Software-Feed (0.5.43, 0.5.44)
- Der Player trägt sich beim Installieren selbst als Softwarequelle in der Box ein (`/etc/opkg/<arch>-smartys-secret-feed.conf`). Die Box erkennt die Architektur und die openATV-Version von selbst und nimmt die passende Feed-Adresse.
- Dadurch steht der Player in der Erweiterungsliste der Box ganz normal drin — wie jedes andere Plugin — und Updates kommen direkt aus dem Feed, ohne dass eine Datei von Hand kopiert werden muss.
- Der Feed liegt auf einer eigenen Adresse, die bewusst nirgends öffentlich genannt wird. Er ist auch für Suchmaschinen gesperrt.
- Der Name der Feed-Quelle endet bewusst auf `-secret-feed.conf`: openATV nimmt in seine Sicherung nur Dateien mit diesem Muster auf. Mit einem anderen Namen war die Quelle nach einem Image-Update weg und openATV fand den Player nicht mehr. So steckt die Quelle in jeder Sicherung der Box.
- Im Feed liegen die letzten drei Fassungen des Players. Ein kleines Skript aus dem Feed holt die gewünschte Fassung und installiert sie über die aktuelle — für den Fall, dass eine neue Fassung etwas mitbringt, das nicht passt.

### Eigener Empfang (Sender der Box) (0.5.42)
- Die Sender des Empfängers (Satellit, Kabel, Antenne) lassen sich jetzt mit einem Klick in den Player übernehmen. Sie stehen dann als eigene Gruppen neben den Gruppen des Anbieters — auch ohne Line.
- Senderlogos für die eigenen Bouquets: nur das Picon, das der Receiver selbst im Ordner `picon` bereithält — ohne jeden Zugriff auf die Line, damit die eigenen Bouquets keinen Datenverkehr erzeugen. Die Vorschau sitzt auf Receivern mit anderem Bildmaß automatisch im Rahmen.
- Zur Wahl: Einstellungen → „Sender des Empfängers“. Dort jedes Bouquet einzeln ein- oder ausschalten, GRÜN übernimmt alles auf einmal, OK zeigt die Sender eines Bouquets, um einzelne davon auszunehmen.
- Die Video-Vorschau in der Senderliste passt sich von selbst an den Empfänger an: Das Plugin misst, in welchem Maßstab der Receiver sein Menü zeigt, und setzt das Video-Fenster genau in den Rahmen. Auf Empfängern, die Menü und Video bei 1080p unterschiedlich skalieren, stand das Video bisher neben dem Rahmen.
- In der Senderliste gelten für diese Sender die gewohnten Möglichkeiten: Sortierung, Favoriten, Gruppen ein- und ausblenden, Vorschau.
- Im Player schaltet UP und DOWN bei diesen Sendern sofort auf den nächsten Sender der Gruppe.
- Das Programm kommt zuerst vom eigenen Empfang, über den Empfänger. Das gilt auch für Sender aus einer Anbieter-Line, wenn die Box sie unter diesem Namen führt. Der Server liefert nur noch, was der eigene Empfang nicht hat.
- Aufnahme und Pause gibt es für die Sender des Empfängers im normalen Fernsehbetrieb der Box.

### Eigene Wiedergabeliste (M3U) (0.5.41)
- Die eigene M3U-Datei kann jetzt direkt auf die Box. Sie wird ohne Line und ohne Panel geöffnet und erscheint im Hauptmenü als eigener Eintrag „Wiedergabeliste“.
- Der Ordner dafür steht in den Einstellungen und im Pairing-Bildschirm: `/etc/enigma2/smartysiptv-playlist`. Wer mag, legt die Datei dort selbst ab (z. B. per FTP).
- Im Pairing-Bildschirm gibt es rechts einen zweiten QR-Code. Er öffnet auf dem Handy eine Seite, auf der die eigene Datei ausgewählt und hochgeladen wird; am PC funktioniert dieselbe Adresse im Browser. Die Seite ist nur erreichbar, solange der Pairing-Bildschirm offen ist, und nur im eigenen Netz.
- Hochgeladene Wiedergabelisten bleiben bei einem Update der Software erhalten.

### Senderliste (0.5.41)
- In einer eigenen Wiedergabeliste zeigt das Programm den Sender, den die Liste selbst benennt. Fehlt diese Angabe, gilt der angezeigte Name.

## [0.5.40] — 13.12.2026

### Programm (EPG)
- „Jetzt“ und „Danach“ richten sich immer nach der aktuellen Uhrzeit. Bleibt die Senderliste länger offen, wechselt die Anzeige von selbst, sobald eine Sendung zu Ende ist.
- Für manche Sender liegen zwei Zeitpläne vor. Es gilt jetzt der eine, der mit dem laufenden Programm übereinstimmt. Dadurch passen Titel und Zeiten wieder zur Uhr.

## [0.5.39] — 13.12.2026

### Programm (EPG)
- Das Programm erscheint sofort: Senderliste und Einblendung lesen es aus dem gespeicherten Programmstand der Box und warten nicht mehr auf eine Abfrage. Quelle ist der EPG-Dienst von Smartys. Die Anbieter-Line wird nur noch gefragt, wenn ein Sender dort fehlt oder der Server nicht erreichbar ist.
- Der gespeicherte Programmstand wird im Hintergrund alle 30 Minuten auf einen neueren Stand geprüft und bei Bedarf frisch geladen. Der alte Stand bleibt dabei bis zum Abschluss sichtbar.

## [0.5.38] — 13.12.2026

### Senderliste
- Oben rechts über dem Vorschaufenster steht jetzt die aktuelle Uhrzeit.
- Lange Sendungstitel stehen über zwei Zeilen und werden nicht mehr abgeschnitten.
- Senderlogo, laufender Titel, Laufzeitbalken und Danach-Titel stehen jetzt in einer Fläche unter dem Vorschaufenster, ohne eigenes Feld: Der Hintergrund bleibt dort voll zu sehen. Ohne Vorschaufenster bleibt die Programmzeile unter der Liste.
- Senderlogos werden passend zu ihrem Platz dargestellt und reichen nicht mehr unter die Schrift.

### Wiedergabe
- Das Senderlogo in der Einblendung unten hat links mehr Platz bekommen; die Schrift beginnt weiter rechts.

### Senderlogos allgemein
- Ein Logo, das erst im Hintergrund geladen wird, erscheint jetzt von selbst. Bis dahin wird kein Logo des vorigen Senders mehr gezeigt.
- Logos, die der Anbieter in einem anderen Bildformat liefert, werden jetzt angezeigt.

## [0.5.37] — 12.12.2026

### Paket
- Die Paket-Beschreibung nennt jetzt die Lizenz des Plugins (MIT). Am Verhalten des Plugins ändert sich nichts.

## [0.5.36] — 12.12.2026

### Sprachen
- **Die Texte folgen der Sprache des Receivers.** Kein Bildschirmtext steht mehr fest im Code; alle laufen über eine Übersetzungsstelle des Plugins. Deutsch bleibt die Grundfassung. Mitgeliefert werden außerdem Englisch, Spanisch, Französisch, Italienisch, Niederländisch, Polnisch, Portugiesisch, Türkisch, Ukrainisch und Arabisch. Fehlt ein Text in der eingestellten Sprache, erscheint die englische Fassung.
- **Gruppenliste:** Beim Verschieben von Gruppen wird die Kopfzeile der Favoriten jetzt unabhängig von der Sprache erkannt.

### Entwicklung
- Bei jedem Bauen und jedem Übertragen in das Repository wird geprüft, ob jeder Text eine englische Fassung hat (`tools/i18n.py`). Eine neue Sprache ist eine Textdatei unter `plugin/locale/<Sprache>/`.

## [0.5.35] — 12.12.2026

### Code-Review vor der Vorstellung beim openATV-Team
Der Code wurde mit den Prüfregeln der openATV-Plugin-Repos durchgesehen und bereinigt. Ruff meldet keinen Befund mehr, Pylint 8,2 von 10 (vorher 7,9). Jede Änderung ist mit Logiktests auf der Box belegt (Python 3.14).

### Behobene Fehler
- **Suche:** Ein Sender aus der Trefferliste ließ sich nicht starten, statt des Players gab es einen Abbruch.
- **Sendergruppen:** Reagiert die Line nicht, erschien statt der gespeicherten Gruppenliste eine Fehlermeldung.
- **Senderliste:** Die Zeile „Jetzt / Danach“ unter der Liste blieb dauerhaft leer. Sie zeigt jetzt die laufende und die folgende Sendung.
- **EPG-Übersicht:** Nachträglich geladene Sender blieben ohne Programm.
- **EPG-Zeiten:** Zeiten aus der freien EPG-Quelle lagen eine Stunde daneben. Der Zwischenspeicher baut sich innerhalb von drei Stunden neu auf.
- **Player:** Der Verbindungswächter lief nach dem Verlassen weiter und konnte den zuletzt gespielten Sender noch einmal starten.
- **Filme und Serien:** Cover wurden beim Blättern sofort geladen und hielten die Bedienung an. Sie kommen jetzt im Hintergrund.
- **Timeshift:** Der Zwischenspeicher bleibt nach dem Verlassen nicht mehr dauerhaft auf der Platte.
- **Trailer, Suche, Einstellungen, Line-Eingabe:** Abfragen liefen nach dem Verlassen des Bildschirms weiter.

### Sicherer
- **Handy-Eingabe:** Die Adresse trägt jetzt ein Zugangswort, das nur auf dem Fernseher steht. Ohne das Wort antwortet der Server nicht, zu lange Eingaben werden abgewiesen.
- **Verschlüsselte Verbindung:** Das Zertifikat der Line wird geprüft. Hat dein Anbieter ein eigenes Zertifikat, in den Einstellungen „Zertifikatsprüfung bei HTTPS-Lines“ ausschalten. Lines mit unverschlüsselter Adresse (`http://`) sind unverändert.
- **Einstellungsdatei:** Beim Speichern wird erst nebenan geschrieben und dann ersetzt. Bricht das Schreiben ab, bleibt die alte Datei unversehrt. Eine beschädigte Datei bleibt unter `.defekt` erhalten, statt still ersetzt zu werden.
- **Diagnose-Ausgabe:** Es gibt eine zentrale Schreibstelle statt fester Dateipfade an fünf Stellen.

### Entwicklung
- Die Prüfdateien der openATV-Plugin-Repos (Ruff und Pylint) liegen im Repository und laufen bei jedem Übertragen automatisch.
- Die README beschreibt jetzt Einrichtung, Funktionen und Netzverbindungen.

## 0.5.34 — 12.12.2026

### Fix (Box .4 — Standbild nach Player-Ende, Rückschalten weiterhin aus)
- **Sender-Merkung vorgezogen:** Der 0.5.33-Fix las `currentlyPlayingServiceReference` zwar korrekt (Property statt Methode), doch im Screen-`__init__` liefert sie zu diesem Build mitunter `None` — zu dem Zeitpunkt ist der TV-Dienst „nicht mehr aktuell". Dadurch blieb `prev` `None` und beim Beenden lief nur `stopService()` (Standbild bleibt). Jetzt wird der vorherige DVB-Kanal **so früh wie möglich** gemerkt — in `plugin.main()`, *vor* dem Öffnen des Hauptmenü-Screens — und in `mainmenu._VORGER_SERVICE` abgelegt. Das Hauptmenü nutzt diesen Wert zuerst und greift nur auf die eigene Abfrage zurück, wenn er fehlt/leer ist.
- **Diagnose:** `plugin.main` loggt den früh gemerkten Sender samt `getCurrentService()` nach `/home/root/logs/smarty_debug.log`.

## 0.5.33 — 12.12.2026

### Fixes (Box .4 — Standbild nach Player-Ende, kein Rückschalten auf den vorherigen Sender)
- **Rück-Channel funktioniert jetzt wirklich:** Die in 0.5.30 eingeführte Funktion „vorherigen Sender merken und beim App-Exit zurückholen" lief seitdem nie — auf openATV 8.1 ist `currentlyPlayingServiceReference` eine *Property* (keine Methode), der Code rief sie aber mit `()` auf. Das warf eine Exception, der gemerkte Sender blieb `None`, und beim Beenden wurde nur `stopService()` statt des Rückschaltens ausgeführt. Jetzt wird der Property-Wert korrekt gelesen (mit `callable()`-Fallback für Methods-Builds).
- **Decoder-Reset beim Exit (Standbild weg):** Nach Ende des Gstreamer-Players verharrt der Kernel-Decoder im `VIDEO_FREEZE`-Zustand (letztes IPTV-Bild = Standbild). Ein nacktes `stopService()` gibt den Decoder nicht frei. Beim Exit wird nun derselbe bewährte Decoder-Reset wie im Vorschau-Pfad (0.5.31) ausgeführt: erst `playService(leere Referenz)` (Decoder wird neu angworfen, `VIDEO_PLAY` statt `FREEZE`), dann `playService(vorheriger Sender)` zurück auf den DVB-Kanal.
- **Diagnose:** Exit-Pfad und Sender-Merkung loggen jetzt nach `/home/root/logs/smarty_debug.log` (was gemerkt wurde, ob Decoder-Reset und Zap liefen) — der Enigma2-Stdout wird sonst nirgends geloggt.

## 0.5.32 — 10.12.2026

### Fix (EPG passt nicht — veralteter Panel-EPG-Cache)
- **CACHE_TTL von 24 h auf 3 h reduziert.** Gemessener Fall: ProSieben Maxx lieferte abends noch den Vormittags-Stand (Storage Wars statt Zeichentrick), weil der Sender sein Programm nach der Mittags-EPG-Erzeugung umgebaut hatte — der Cache lief aber weiter.
- **refresh_if_stale():** Beim Öffnen der Senderliste prüft das Plugin das Cache-Alter und lädt bei Überschreitung der TTL im Hintergrund frisch (Anzeige blockiert nicht, der alte Index bleibt bis zum fertigen Reload sichtbar).


## 0.5.31 — 10.12.2026

### Fix (Box .54 — Standbild im Vollbild)
- **Kernel-Decoder-Reset:** Vor dem Öffnen des Vollbild-Players wird der Service-Reset über playService(None) ausgeführt. Der Kernel schaltet damit den Decoder komplett ab (VIDEO_FREEZE → Video-Stop), danach startet der Vollbild-Service eine neue Decode-Session — statt im Standbild zu hängen.


## 0.5.30 — 10.12.2026

### Fixes (Box .54 — Live-TV läuft dort)
- **Vollbild-Standbild gefixt:** Die Live-Vorschau hält den exteplayer3-Decoder-Prozess. Vor dem Öffnen des Vollbild-Players wird der Vorschau-Service sauber gestoppt und der Player leicht verzögert (400 ms) gestartet, damit der Decoder frei ist — Videobild läuft wieder.
- **App-Exit → Rück-Channel:** Der TV-Sender, der vor dem Player-Start lief, wird gemerkt und beim Beenden der App automatisch zurückgeholt (statt schwarz zu bleiben).


## 0.5.29 — 10.12.2026

### Fix (KRITISCH, Live-TV-Senderliste)
- **"list indices must be integers or slices, not str" ENDGÜLTIG gefixt (Messung auf der Test-Box im Buero):** In der Cache-Datei `.smartysiptv-listcache.json` lag `live_streams` als *Liste* statt *dict* (Altbestand). Jeder Aufruf von `list_cache_put("live_streams", streams, category_id)` — also das Öffnen einer Sendergruppe — knallte bei `entry[key][str(sub)] = data`. Fix: `list_cache_put` erzwingt beim Sub-Key das dict-Schema; ungültige Altbestände werden sauber überschrieben.


## 0.5.28 — 10.12.2026

### Debug
- **Traceback in Datei:** Fehler der Senderliste/Kategorien schreiben jetzt in `/home/root/logs/smarty_debug.log` (stdout der Enigma2-Instanz wird beim Live-Betrieb sonst nirgends geloggt).


## 0.5.27 — 10.12.2026

### Debug
- **Traceback-Logging** in Live-TV-Senderliste und Kategorien (screens_base, channellist, categories) — Fehler beim Laden schreiben jetzt den vollen Python-Traceback in den Enigma2-Log, damit die exakte Zeile lokalisiert werden kann.


## 0.5.26 — 10.12.2026

### Fix (Wichtig für Updates)
- **"Alte Version" beim Wiederoeffnen gefixt:** Enigma2 hält Python-Module im Speicher — nach einem Plugin-Update startete beim Wiederoeffnen der alte Code statt der installierten Version (ohne GUI-Neustart). `plugin.py` leert jetzt beim Öffnen den Modul-Cache des Plugin-Packs, so dass immer die installierte Version geladen wird.


## 0.5.25 — 10.12.2026

### Neu
- **EXIT-Abfrage im Hauptmenü:** Beim Drücken der EXIT-Taste fragt der Player jetzt "Willst du den Player wirklich beenden?" (Ja/Nein). Bei "Ja" werden alle laufenden Streams gestoppt und die App sauber beendet — kein Rest-Stream im Hintergrund.


## 0.5.24 — 10.12.2026

### Bugfix (KRITISCH, betrifft Boxen mit altem Cache)
- **"list indices must be integers or slices, not str" beim Öffnen der Senderliste gefixt:** Die Last-Good-Cache-Datei (`.smartysiptv-listcache.json`) kann durch eine Vorab-Version ein *Liste* statt eines *Dicts* enthalten. `_list_cache_all()` validiert jetzt das Datei-Schema: nicht-Dict-Inhalte werden ignoriert, der Cache baut sich sauber neu auf.
- Betroffene Boxen (z.B. die Test-Box im Buero) laden Live-TV wieder normal.


## 0.5.23 — 10.12.2026

### Bugfix (KRITISCH)
- **Live-TV-Senderliste komplett gefixt:** Beim Öffnen einer Kategorie-Gruppe gab `Channellist._fetch()` im Fehlerfall ein einzelnes `None` (blankes `return`) zurück, statt `(items, status)`. Das löste beim Destrukturieren `cannot unpack non-iterable NoneType object` aus. Die Methode gibt jetzt garantiert immer ein Tupel zurück.


## 0.5.22 — 10.12.2026

### Neu
- **Einstellungen → Footer:** LAN-IP, WAN-IP und App-Version sind jetzt zusammen in der Statuszeile (Footer) — der doppelte Listen-Eintrag ist raus.

### Bugfix
- **Live-TV "cannot unpack non-iterable NoneType object" gefixt:** Die Selektions-Entpackungen in `search.py` (und `channellist.py`) sind jetzt defensive gegen leere Einträge (None statt Tupel).


## 0.5.21 — 10.12.2026

### Bugfix
- **Live-TV-Crash "cannot unpack non-iterable NoneType object" gefixt:** `epgbackup.lookup()` kann bei fehlender Quelle `None` zurückgeben statt des erwarteten `(now, next)`-Tupels; `streamplayer.py` prüft jetzt das Ergebnis, bevor es destrukturiert wird.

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
