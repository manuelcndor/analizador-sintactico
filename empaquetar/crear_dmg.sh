#!/bin/bash
# Crea «Analizador sintáctico.dmg».  Uso: crear_dmg.sh PYTHON_DE_CONSTRUCCION DIR_TEMPORAL [DIR_SALIDA]
# El Python necesita: stanza, torch, pyinstaller, pywebview y pillow.
set -euo pipefail
PY=$1; T=$2; RAIZ=$(cd "$(dirname "$0")/.." && pwd); SALIDA=${3:-$RAIZ}
APP="$T/dist/Analizador sintáctico.app"
MODELOS=$("$PY" -c "import stanza.resources.common as c; print(c.DEFAULT_MODEL_DIR)")
mkdir -p "$T"; rm -rf "$T/dist" "$T/dmg"

"$PY" "$RAIZ/empaquetar/icono.py" "$T/icono.iconset"
iconutil -c icns "$T/icono.iconset" -o "$T/icono.icns"

"$PY" -m PyInstaller --noconfirm --clean --windowed --log-level WARN --name AnalizadorSintactico \
  --icon "$T/icono.icns" --osx-bundle-identifier local.analizador.sintactico \
  --distpath "$T/dist" --workpath "$T/build" --specpath "$T" --paths "$RAIZ/empaquetar/sustitutos" --paths "$RAIZ" \
  --add-data "$RAIZ/web:web" --collect-submodules stanza.pipeline --collect-submodules stanza.models.common \
  --exclude-module tkinter --exclude-module matplotlib --exclude-module tensorboard --exclude-module PIL \
  --exclude-module udapi --exclude-module colorama --exclude-module termcolor \
  "$RAIZ/empaquetar/app.py"
mv "$T/dist/AnalizadorSintactico.app" "$APP"

# los modelos se añaden después (clonados, sin ocupar el doble) y luego se firma todo
mkdir "$APP/Contents/Resources/modelos"
for l in es en ru resources.json; do cp -Rc "$MODELOS/$l" "$APP/Contents/Resources/modelos/"; done
"$PY" "$RAIZ/empaquetar/licencias.py" "$T/build/AnalizadorSintactico/PYZ-00.toc" "$APP/Contents/Resources/Licencias y créditos.txt"
P="$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName 'Analizador sintáctico'" -c "Set :CFBundleName 'Analizador sintáctico'" \
  -c "Set :CFBundleShortVersionString 1.0.1" "$P"
/usr/libexec/PlistBuddy -c "Add :LSMinimumSystemVersion string 14.0" "$P" 2>/dev/null || /usr/libexec/PlistBuddy -c "Set :LSMinimumSystemVersion 14.0" "$P"
/usr/libexec/PlistBuddy -c "Add :CFBundleDevelopmentRegion string es" "$P" 2>/dev/null || /usr/libexec/PlistBuddy -c "Set :CFBundleDevelopmentRegion es" "$P"
# sin esto macOS bloquea la página del servidor interno y la ventana sale vacía
/usr/libexec/PlistBuddy -c "Add :NSAppTransportSecurity dict" -c "Add :NSAppTransportSecurity:NSAllowsLocalNetworking bool true" "$P"
codesign --force --sign - "$APP"
codesign --verify --strict "$APP"
echo "Aplicación lista: $(du -sh "$APP" | cut -f1)"

# imagen de disco con acceso directo a Aplicaciones
mkdir "$T/dmg"; cp -Rc "$APP" "$T/dmg/"; ln -s /Applications "$T/dmg/Aplicaciones"
cp "$APP/Contents/Resources/Licencias y créditos.txt" "$T/dmg/"
hdiutil create -quiet -ov -volname "Analizador sintáctico" -srcfolder "$T/dmg" -format ULFO "$T/nuevo.dmg"
mv -f "$T/nuevo.dmg" "$SALIDA/Analizador sintáctico.dmg"
rm -rf "$T/dmg"
echo "Creado: $(du -h "$SALIDA/Analizador sintáctico.dmg" | cut -f1)"
