#!/usr/bin/env python3
"""Versionslog des Enigma2-Boards (forum.smartys.tech/d/14) lesen oder ergaenzen.

Laeuft auf dem Server. Liest das Zugangswort des Forums aus
~/docker-host/flarum/CREDENTIALS.txt (Zeile 3) und gibt es niemals aus.

    python3 forum_log.py lesen
    python3 forum_log.py einfuegen /tmp/neu.md      # Blöcke vor dem neuesten Block einfuegen
"""
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

BASIS = "https://forum.smartys.tech"
DISKUSSION = "14"
GLAS = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def wort():
    zeilen = pathlib.Path.home().joinpath("docker-host/flarum/CREDENTIALS.txt").read_text().splitlines()
    return re.sub(r"^[^:]*:\s*", "", zeilen[2]).strip()


def send(methode, pfad, daten=None, kopf=None):
    k = {"Accept": "application/vnd.api+json"}
    k.update(kopf or {})
    roh = None
    if daten is not None:
        roh = json.dumps(daten).encode()
        k["Content-Type"] = "application/json"
    a = urllib.request.Request(BASIS + pfad, data=roh, headers=k, method=methode)
    try:
        with GLAS.open(a, timeout=30) as r:
            text = r.read()
            return r.status, (json.loads(text) if text else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "replace")


def schutz():
    """Schutztoken der Seite und Token nach der Anmeldung holen."""
    with GLAS.open(BASIS + "/", timeout=30) as r:
        seite = r.read().decode("utf-8", "replace")
    m = re.search(r'csrfToken\\?":\\?"([^"\\]+)', seite)
    if not m:
        raise SystemExit("Schutztoken der Seite nicht gefunden")
    return m.group(1)


def anmelden(pw):
    s, ant = send("POST", "/login", {"identification": "admin", "password": pw},
                  {"X-CSRF-Token": schutz()})
    if s not in (200, 201):
        raise SystemExit("Anmeldung fehlgeschlagen: %s %s" % (s, ant))
    return ant["token"]


def beitrag_id(token):
    s, ant = send("GET", "/api/discussions/%s" % DISKUSSION, kopf={"Authorization": "Bearer " + token})
    if s != 200:
        raise SystemExit("Diskussion nicht lesbar: %s" % s)
    daten = ant["data"]
    if daten["attributes"].get("firstPostId"):
        return str(daten["attributes"]["firstPostId"])
    erste = daten.get("relationships", {}).get("firstPost", {}).get("data") or {}
    if erste.get("id"):
        return str(erste["id"])
    s, ant = send("GET", "/api/posts?filter[discussion]=%s&page[limit]=1&sort=createdAt" % DISKUSSION,
                  kopf={"Authorization": "Bearer " + token})
    if s != 200 or not ant.get("data"):
        raise SystemExit("erster Beitrag nicht lesbar: %s" % s)
    return str(ant["data"][0]["id"])


def inhalt(post_id, token):
    s, ant = send("GET", "/api/posts/%s" % post_id, kopf={"Authorization": "Bearer " + token})
    if s != 200:
        raise SystemExit("Beitrag nicht lesbar: %s" % s)
    return ant["data"]["attributes"]["content"]


def hauptprogramm():
    art = sys.argv[1] if len(sys.argv) > 1 else "lesen"
    token = anmelden(wort())
    post_id = beitrag_id(token)
    text = inhalt(post_id, token)
    if art == "lesen":
        print("Beitrag", post_id, "| Zeichen:", len(text), "| Überschriften:",
              re.findall(r"^#+ .*$", text, re.M)[:8])
        print("---- Anfang ----")
        print("\n".join(text.splitlines()[:16])[:1500])
        return
    if art == "kommentare":
        s, ant = send("GET", "/api/posts?filter[discussion]=%s&page[limit]=3&sort=-createdAt" % DISKUSSION,
                      kopf={"Authorization": "Bearer " + token})
        if s != 200:
            raise SystemExit("Kommentare nicht lesbar: %s %s" % (s, str(ant)[:300]))
        for p in ant.get("data", []):
            a = p["attributes"]
            print("--- Kommentar", p["id"], a.get("createdAt", "")[:16], "| Zeichen:", len(a.get("content") or ""))
            print("\n".join((a.get("content") or "").splitlines()[:12])[:900])
        return
    if art != "schreiben":
        raise SystemExit("unbekannte Aufgabe")
    neu = (sys.stdin.read() if sys.argv[2] == "-" else pathlib.Path(sys.argv[2]).read_text()).strip("\n")
    s, ant = send("GET", "/api/posts?filter[discussion]=%s&page[limit]=50" % DISKUSSION,
                  kopf={"Authorization": "Bearer " + token})
    # Die Version steht in der Ueberschrift des Textes ("## 0.5.36 — Datum" oder "## [0.5.36] — Datum").
    fund = re.search(r"^## \[?(\d+\.\d+\.\d+)(?![\d])", neu, re.M)
    version = fund.group(1) if fund else None
    if s == 200 and version and any(
            re.search(r"(?<![\d.])%s(?![\d])" % re.escape(version), p["attributes"].get("content") or "")
            for p in ant.get("data", [])):
        print("%s steht bereits im Versionslog — nichts geschrieben" % version)
        return
    s, ant = send("POST", "/api/posts",
                  {"data": {"type": "posts", "attributes": {"content": neu},
                            "relationships": {"discussion": {"data": {"type": "discussions", "id": DISKUSSION}}}}},
                  {"Authorization": "Bearer " + token, "X-CSRF-Token": schutz()})
    if s not in (200, 201):
        raise SystemExit("Schreiben fehlgeschlagen: %s %s" % (s, ant))
    neu_id = str(ant.get("data", {}).get("id"))
    s, kont = send("GET", "/api/posts/%s" % neu_id, kopf={"Authorization": "Bearer " + token})
    print("Schreiben: HTTP 201 | Kommentar-ID %s | zurueckgelesen: HTTP %s | %s enthalten: %s | Zeichen: %s" % (
        neu_id, s, version, version in (kont.get("data", {}).get("attributes", {}).get("content") or "") if version else False,
        len(kont.get("data", {}).get("attributes", {}).get("content") or "")))


if __name__ == "__main__":
    hauptprogramm()
