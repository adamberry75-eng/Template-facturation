#!/bin/bash
# Fabrique l'icône « Facturation Oumami » dans le dossier Applications, avec une copie dans le dossier du projet. À relancer si le dépôt change de place.
set -e
DEPOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="/Applications/Facturation Oumami.app"
TMP="$(mktemp -d)"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/facturation" <<SCRIPT
#!/bin/bash
exec "$DEPOT/lanceur/lancer.sh"
SCRIPT
chmod +x "$APP/Contents/MacOS/facturation"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Facturation Oumami</string>
  <key>CFBundleDisplayName</key><string>Facturation Oumami</string>
  <key>CFBundleIdentifier</key><string>com.oumamirecords.facturation</string>
  <key>CFBundleExecutable</key><string>facturation</string>
  <key>CFBundleIconFile</key><string>icone</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PLIST
mkdir "$TMP/icone.iconset"
for t in 16 32 128 256 512; do
  sips -z $t $t "$DEPOT/lanceur/icone.png" --out "$TMP/icone.iconset/icon_${t}x${t}.png" >/dev/null
  sips -z $((t*2)) $((t*2)) "$DEPOT/lanceur/icone.png" --out "$TMP/icone.iconset/icon_${t}x${t}@2x.png" >/dev/null
done
iconutil -c icns "$TMP/icone.iconset" -o "$APP/Contents/Resources/icone.icns"
rm -rf "$TMP"
touch "$APP"
# Une copie dans le dossier du projet, pour la retrouver facilement.
rm -rf "$DEPOT/Facturation Oumami.app"
cp -R "$APP" "$DEPOT/Facturation Oumami.app"
echo "$APP"
