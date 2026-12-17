#!/bin/bash
# Baut das Smartys-IPTV-IPK (Alpha) für Enigma2/OpenATV.
# Das Python-Plugin ist architektur-unabhängig (Architecture: all).
set -e
cd "$(dirname "$0")"

VERSION=$(awk '/^Version:/ {print $2}' CONTROL/control)
PKG="enigma2-plugin-extensions-smartysiptv_${VERSION}_all.ipk"
BUILD="$(mktemp -d)"
PLUGIN_DIR="$BUILD/usr/lib/enigma2/python/Plugins/Extensions/SmartysIPTV"

echo "== Baue $PKG =="

# --- data.tar.gz: Plugin-Dateien -------------------------------------------
mkdir -p "$PLUGIN_DIR"
# Uebersetzungen: pruefen (jeder Text braucht eine englische Fassung) und
# die lesbaren .po-Dateien in ladbare .mo-Dateien uebersetzen.
python3 tools/i18n.py pruefen
python3 tools/i18n.py bauen
# version.py wird JEDEM Build automatisch generiert: Die UI liest die
# Versions-Anzeige (Einstellungen-Footer) aus dieser Datei — so stimmt die
# angezeigte Version IMMER mit der installierten Packet-Version ueberein
# (bug: settings.py hatte APP_VERSION = "0.5.22" hart einkodiert).
printf '# Automatisch von build.sh generiert — NICHT manuell editieren.\nAPP_VERSION = "%s"\n' "$VERSION" > "$PLUGIN_DIR/version.py"
cp -r plugin/. "$PLUGIN_DIR/"
# __init__.py gehoert mit ins Paket: dort steht die Uebersetzung der
# Bildschirmtexte (kein Einstiegspunkt, der bleibt in plugin.py).
# Die Uebersetzungen liegen in locale/ (lesbar als .po, geladen als .mo).
find "$PLUGIN_DIR" -name '*.pyc' -delete
find "$PLUGIN_DIR" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
# Sicherungen (*.bak.*) und Editor-Reste gehoeren nicht ins Paket: sonst
# liegen die alten Fassungen mit im Plugin-Ordner der Box.
find "$PLUGIN_DIR" \( -name '*.bak.*' -o -name '*.bak-*' -o -name '*~' \) -delete

(cd "$BUILD" && tar czf data.tar.gz usr)

# --- control.tar.gz ---------------------------------------------------------
mkdir -p "$BUILD/ctrl"
cp CONTROL/control "$BUILD/ctrl/control"
# postinst: nach Installation den Smartys-Feed als Softwarequelle eintragen
# und Enigma2 zum Neuladen auffordern. Liegt CONTROL/postinst vor, wird es
# verwendet, sonst der einfache Hinweis.
if [ -f CONTROL/postinst ]; then
    cp CONTROL/postinst "$BUILD/ctrl/postinst"
else
    cat > "$BUILD/ctrl/postinst" << 'EOF'
#!/bin/sh
echo "Smartys IPTV installiert. Bitte Enigma2 neu starten (GUI-Neustart)."
exit 0
EOF
fi
chmod 755 "$BUILD/ctrl/postinst"
(cd "$BUILD/ctrl" && tar czf "$BUILD/control.tar.gz" .)

# --- debian-binary ----------------------------------------------------------
printf '2.0\n' > "$BUILD/debian-binary"

# --- IPK (ar-Archiv) --------------------------------------------------------
rm -f "$PKG"
(cd "$BUILD" && ar r "$OLDPWD/$PKG" debian-binary control.tar.gz data.tar.gz)

rm -rf "$BUILD"
echo "== Fertig: $PKG =="
ls -la "$PKG"
