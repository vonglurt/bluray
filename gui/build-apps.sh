#!/bin/bash
# Builds the Blu-ray Finder apps (drag-and-drop droplets) from the .js files next to this script.
#   ./build-apps.sh                 -> ~/Applications/Blu-ray/Old dialog-box apps
#   ./build-apps.sh /some/folder    -> that folder
# Rebuilding makes macOS ask once more for Downloads access the first time each app runs.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tool="$(cd "$here/.." && pwd)/bluray.py"
out="${1:-$HOME/Applications/Blu-ray/Old dialog-box apps}"
icons=/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources
mkdir -p "$out"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

build() {   # build "App Name" source.js [system icon name]
  local app="$out/$1.app"
  { sed "s|@TOOL@|$tool|" "$here/common.js"; echo; cat "$here/$2"; } > "$tmp/$2"
  rm -rf "$app"
  osacompile -l JavaScript -o "$app" "$tmp/$2"
  if [ -n "${3:-}" ] && [ -f "$icons/$3.icns" ]; then
    cp "$icons/$3.icns" "$app/Contents/Resources/droplet.icns"
    rm -f "$app/Contents/Resources/Assets.car"
    /usr/libexec/PlistBuddy -c "Delete :CFBundleIconName" "$app/Contents/Info.plist" 2>/dev/null || true
    codesign --force --sign - "$app" 2>/dev/null
  fi
  touch "$app"
  echo "built $app"
}

build "1 Preview Discs"     preview.js
build "2 Make Disc Folders" make.js    BurnableFolderIcon
build "3 Burn Disc"         burn.js    BurningIcon
build "Add to Disc"         add.js
build "Undo Disc Folder"    undo.js
cp "$here/Read Me.txt" "$(dirname "$out")/Read Me.txt"
