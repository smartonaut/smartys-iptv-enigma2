# -*- coding: utf-8 -*-
"""Smartys IPTV — Handy-Texteingabe (lokaler Web-Server).

Wenn ein Eingabe-Screen offen ist, läuft hier ein winziger HTTP-Server
(nur Python-Stdlib) auf Port 8080. Der Nutzer öffnet im Handy-Browser
(gleiches WLAN) die Adresse aus dem QR-Code auf dem Fernseher, tippt dort
Text (Passwort, Suchbegriff …) und die Box verarbeitet ihn sofort. Kein
Fernbedienungs-Gefummel mehr.

Sicherheit: Der Server existiert NUR solange der aufrufende Screen offen
ist und wird beim Schließen sofort beendet. Die Adresse trägt ein
Zugangswort, das bei jedem Start neu gewürfelt und nur auf dem Fernseher
angezeigt wird — ohne dieses Wort antwortet der Server nicht. Die Eingabe
ist auf wenige Kilobyte begrenzt, Verbindungen ohne Daten werden
geschlossen.
"""

import json
import secrets
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from . import _

PORT = 8080

# Hoechstlaenge der Eingabe in Bytes — die Formulare brauchen wenige hundert.
MAX_BODY = 8192
# Hoechstgroesse einer hochgeladenen Datei (Wiedergabeliste) in Bytes.
MAX_UPLOAD = 32 * 1024 * 1024

_PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
body { font-family: -apple-system, sans-serif; background: #0b0e14; color: #e8eefc;
       display: flex; justify-content: center; padding: 24px; margin: 0; }
.card { background: #11172a; border: 1px solid #232c42; border-radius: 12px;
        padding: 24px; max-width: 420px; width: 100%; }
h1 { font-size: 20px; color: #ffc94d; margin: 0 0 8px; }
p { color: #6b7a99; font-size: 14px; line-height: 1.4; }
input { width: 100%; box-sizing: border-box; padding: 12px;
        font-size: 16px; background: #0b0e14; color: #e8eefc;
        border: 1px solid #232c42; border-radius: 8px; margin: 12px 0; }
button { width: 100%; padding: 12px; font-size: 16px; background: #ffc94d;
        color: #0b0e14; border: none; border-radius: 8px; font-weight: 600; }
.ok { color: #6fcf9f; font-weight: 600; }
.err { color: #ff9b9b; font-weight: 600; }
.up { border-top: 1px solid #232c42; margin-top: 20px; padding-top: 12px; }
.uph { margin: 0; }
.upstatus { min-height: 20px; color: #e8eefc; margin: 8px 0 0; }
</style></head><body>
<div class="card">
  <h1>__TITLE__</h1>
  <p>__HINT__</p>
  __FORMULAR__
  __UPLOAD__
  __STATUS__
</div></body></html>"""

# Standardwerte (Passwort-Eingabe); jeder start()-Aufruf setzt sie neu und
# ueberschreibt nur, was der aufrufende Screen tatsaechlich angibt.
_STANDARD = {
    "title": "Smartys IPTV",
    "hint": _("Gib dein Sicherheits-Passwort ein, um die Line zu entsperren."),
    "field_type": "password",
    "placeholder": _("Passwort"),
    "button": _("Entsperren"),
    "form": "",
    "upload_hint": _("Datei auswählen und hochladen."),
    "upload_button": _("Hochladen"),
}
_params = dict(_STANDARD)

# Felder fuer Mehrfach-Eingabe: [(name, label, typ, placeholder), ...]
# Ist fields gesetzt, liefert der Callback ein dict statt eines str.
_fields = None

_server = None
_thread = None
_callback = None
# Zugangswort der laufenden Sitzung (leer, solange kein Server laeuft).
_token = ""
# Datei-Upload: Callback (dateiname, text) -> (ok, meldung); None = kein Upload.
_upload = None
# True: die Seite zeigt nur den Upload, kein Textformular.
_nur_upload = False


def _form_html():
    """HTML fuer das Formular: ein Feld (klassisch) oder mehrere."""
    if not _fields:
        return ('<input type="%s" name="text" autocomplete="off" autofocus\n'
                '           placeholder="%s" autocapitalize="off">'
                % (_params["field_type"], _params["placeholder"]))
    teile = []
    for i, (name, label, typ, platzhalter) in enumerate(_fields):
        teile.append(
            '<label for="f_%s">%s</label>'
            '<input id="f_%s" type="%s" name="%s" autocomplete="off"%s '
            'placeholder="%s" autocapitalize="off" spellcheck="false">'
            % (name, label, name, typ, name,
               " autofocus" if i == 0 else "", platzhalter))
    return "".join(teile)


def _js_text(text):
    """Ein Text als JavaScript-Zeichenkette (mit Anfuehrungszeichen)."""
    return json.dumps(str(text), ensure_ascii=False)


def _formular_html():
    """Das Textformular; bei einer reinen Upload-Seite bleibt es weg."""
    if _nur_upload:
        return ""
    return ('<form method="post">%s<button type="submit">%s</button></form>'
            % (_form_html(), _params["button"]))


def _upload_html():
    """Datei-Auswahl mit Hochladen-Knopf.

    Der Browser schickt die Datei als Rohdaten an dieselbe Adresse (mit
    Dateiname als Abfrage); so braucht es kein Zerlegen von Formulardaten
    und es funktioniert auf Handys wie auf Rechnern.
    """
    if not _upload:
        return ""
    return (
        '<div class="up"><p class="uph">%s</p>'
        '<input type="file" id="datei" accept=".m3u,.m3u8,text/plain,'
        'application/vnd.apple.mpegurl,audio/x-mpegurl,audio/mpegurl">'
        '<button type="button" id="senden">%s</button>'
        '<p id="up_status" class="upstatus"></p></div>'
        '<script>'
        'function meldung(t){var b=document.getElementById("senden");'
        'b.disabled=false;b.textContent=%s;'
        'document.getElementById("up_status").textContent=t;}'
        'function hochladen(){'
        'var f=document.getElementById("datei").files[0];'
        'if(!f){meldung(%s);return;}'
        'var b=document.getElementById("senden");b.disabled=true;b.textContent="…";'
        'var x=new XMLHttpRequest();'
        'x.open("POST",location.pathname+"?upload="+encodeURIComponent(f.name));'
        'x.setRequestHeader("Content-Type","application/octet-stream");'
        'x.onload=function(){try{meldung(JSON.parse(x.responseText).text);}'
        'catch(e){meldung(%s);}};'
        'x.onerror=function(){meldung(%s);};'
        'x.send(f);}'
        'document.getElementById("senden").addEventListener("click",hochladen);'
        '</script>'
        % (_params["upload_hint"], _params["upload_button"], _js_text(_params["upload_button"]),
           _js_text(_("Wähle zuerst eine Datei aus.")),
           _js_text(_("Hochladen fehlgeschlagen — erneut versuchen.")),
           _js_text(_("Hochladen fehlgeschlagen — erneut versuchen."))))


class _Handler(BaseHTTPRequestHandler):
    timeout = 10  # eine Verbindung, von der nichts kommt, nicht ewig halten

    def _page(self, status):
        html = _PAGE
        werte = dict(_params)
        werte["formular"] = _formular_html()
        werte["upload"] = _upload_html()
        for key, val in werte.items():
            html = html.replace("__%s__" % key.upper(), val)
        return html.replace("__STATUS__", status)

    def _kurz(self, code, text):
        """Antwort ohne Seite (unberechtigte oder uebergrosse Anfrage)."""
        daten = text.encode("utf-8")
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        try:
            self.wfile.write(daten)
        except Exception:
            pass

    def _berechtigt(self):
        """True, wenn die Anfrage das Zugangswort dieser Sitzung traegt."""
        if not _token:
            return False
        pfad = urllib.parse.urlparse(self.path).path.strip("/")
        try:
            return secrets.compare_digest(pfad, _token)
        except TypeError:
            return False  # Pfad mit Zeichen ausserhalb des Zugangsworts

    def do_GET(self):
        if not self._berechtigt():
            self._kurz(404, _("Nicht gefunden"))
            return
        self._respond(self._page(""))

    def do_POST(self):
        if not self._berechtigt():
            self._kurz(404, _("Nicht gefunden"))
            return
        abfrage = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "upload" in abfrage:
            self._hochladen(abfrage["upload"][0])
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self._kurz(413, _("Eingabe zu lang"))
            return
        body = self.rfile.read(length).decode("utf-8", "replace")
        params = urllib.parse.parse_qs(body)
        ok = False
        if _fields:
            daten = {}
            for name, _label, _typ, _pl in _fields:
                daten[name] = (params.get(name) or [""])[0].strip()
            if any(daten.values()) and _callback:
                ok = _callback(daten)
        else:
            text = (params.get("text") or [""])[0]
            if text and _callback:
                ok = _callback(text)
        if ok:
            status = '<p class="ok">&check; Übernommen &mdash; du kannst das Handy weglegen.</p>'
        else:
            status = '<p class="err">Fehler &mdash; versuche es erneut.</p>'
        self._respond(self._page(status))

    def _hochladen(self, name):
        """Empfaengt eine Datei als Rohdaten und reicht sie dem Bildschirm weiter.

        Antwort immer als JSON {"ok": …, "text": …}; die Seite zeigt den Text.
        """
        if not _upload:
            self._kurz(404, _("Nicht gefunden"))
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_UPLOAD:
            self._kurz(413, _("Datei zu groß"))
            return
        daten = self.rfile.read(length) if length > 0 else b""
        try:
            ok, meldung = _upload(name, daten.decode("utf-8", "replace"))
        except Exception as e:
            ok, meldung = False, str(e)[:120]
        antwort = json.dumps({"ok": bool(ok), "text": meldung}, ensure_ascii=False)
        daten = antwort.encode("utf-8")
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        try:
            self.wfile.write(daten)
        except Exception:
            pass

    def _respond(self, html):
        data = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass  # keine Log-Ausgabe auf der Box


def start(callback, title=None, hint=None, field_type=None,
          placeholder=None, button=None, fields=None, upload=None,
          nur_upload=False):
    """Startet den Server in einem Daemon-Thread. Rückgabe: Port.

    fields: optionale Liste [(name, label, typ, placeholder), ...] fuer ein
    Formular mit mehreren Feldern. Der Callback bekommt dann ein dict
    {name: wert} statt eines einzelnen Strings. Die gueltige Adresse steht
    danach in urls() (sie traegt das Zugangswort dieser Sitzung).

    upload: Callback (dateiname, text) -> (ok, meldung) fuer eine Datei, die
    im Browser ausgewaehlt und hochgeladen wird; die Seite bekommt dafuer
    eine Datei-Auswahl. nur_upload=True blendet das Textformular aus.
    """
    global _server, _thread, _callback, _fields, _token, _upload, _nur_upload
    stop()
    # Zugangswort je Sitzung neu wuerfeln: es steht nur in der Adresse auf
    # dem Fernseher (QR-Code), nirgends sonst.
    _token = secrets.token_hex(6).upper()
    _fields = list(fields) if fields else None
    _params.clear()
    _params.update(_STANDARD)
    if title is not None:
        _params["title"] = title
    if hint is not None:
        _params["hint"] = hint
    if field_type is not None:
        _params["field_type"] = field_type
    if placeholder is not None:
        _params["placeholder"] = placeholder
    if nur_upload:
        # Reines Hochladen: ohne eigene Vorgaben passen die Worte zur Datei,
        # nicht zum Passwort.
        _params["title"] = title or _("Wiedergabeliste hochladen")
        _params["hint"] = hint or _("Datei auswählen und hochladen.")
    if nur_upload and upload is None:
        # Ohne Empfangs-Routine gaebe es eine Seite ohne Dateiauswahl.
        raise ValueError("nur_upload braucht eine Empfangs-Routine (upload=)")
    if button is not None:
        _params["button"] = button
    _callback = callback
    _upload = upload
    _nur_upload = bool(nur_upload)
    _server = HTTPServer(("0.0.0.0", PORT), _Handler)
    _thread = threading.Thread(target=_server.serve_forever, daemon=True)
    _thread.start()
    return PORT


def stop():
    global _server, _thread, _callback, _fields, _token, _upload, _nur_upload
    _callback = None
    _fields = None
    _token = ""
    _upload = None
    _nur_upload = False
    if _server is not None:
        try:
            _server.shutdown()
        except Exception:
            pass
        try:
            _server.server_close()
        except Exception:
            pass
    _server = None
    _thread = None
    _callback = None


def lan_ip():
    """Ermittelt die LAN-IP der Box fuer die Handy-URL.

    NICHT ueber eine Route zu 8.8.8.8 raten: geht der Verkehr ueber einen
    VPN-Tunnel (tun0), liefert das die Tunnel-Adresse (10.x) - die ist im
    WLAN nicht erreichbar und der QR-Code zeigt ins Leere.
    Stattdessen das echte LAN-Interface (eth0/wlan0) nehmen.
    """
    ips = accessible_ips()
    return ips[0][1] if ips else "127.0.0.1"


def accessible_ips():
    """Alle Adressen, unter denen die Handy-Seite erreichbar sein kann.

    Reihenfolge: LAN zuerst (gleiches WLAN), dann VPN (Handy mit Tunnel).
    Rueckgabe: [(label, ip), ...] mit label "LAN" bzw. "VPN".
    """
    import re
    import subprocess
    skip_prefix = ("lo", "docker", "br-", "veth")
    vpn_prefix = ("tun", "tap", "wg")
    lan, vpn = [], []
    try:
        out = subprocess.run(
            ["ip", "-4", "-o", "addr", "show"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=5).stdout.decode("utf-8", "replace")
        for line in out.splitlines():
            m = re.search(r"^\d+:\s+(\S+)\s+inet\s+(\d+\.\d+\.\d+\.\d+)", line)
            if not m:
                continue
            iface, ip = m.group(1), m.group(2)
            if iface.startswith(skip_prefix):
                continue
            if ip.startswith("169.254.") or ip.startswith("127."):
                continue
            entry = ("VPN" if iface.startswith(vpn_prefix) else "LAN", ip)
            (vpn if entry[0] == "VPN" else lan).append(entry)
    except Exception:
        pass

    if not lan and not vpn:
        # Fallback: alte Methode (nur wenn 'ip' fehlt)
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            lan = [("LAN", s.getsockname()[0])]
        except Exception:
            pass
        finally:
            s.close()
    return lan + vpn


def urls(port=None):
    """Fertige Handy-Adressen inkl. Port und Zugangswort, LAN zuerst."""
    if port is None:
        port = PORT
    pfad = "/" + _token if _token else ""
    return [(label, "http://%s:%d%s" % (ip, port, pfad))
            for label, ip in accessible_ips()]
