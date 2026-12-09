#!/bin/bash
# Builds "Blu-ray Archiver.app" (a native window app) from Sources/*.swift with the Command Line Tools.
#   ./build.sh                  -> ~/Applications/Blu-ray/Blu-ray Archiver.app
#   ./build.sh /some/folder     -> that folder
# The app runs ../bluray.py for everything. After a rebuild, macOS asks once more for Downloads access.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tool="$(cd "$here/.." && pwd)/bluray.py"
out="${1:-$HOME/Applications/Blu-ray}"
app="$out/Blu-ray Archiver.app"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

swiftc -O -parse-as-library -swift-version 5 -target "$(uname -m)-apple-macos14.0" \
    -o "$tmp/Blu-ray Archiver" "$here"/Sources/*.swift

mkdir -p "$out"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$tmp/Blu-ray Archiver" "$app/Contents/MacOS/"
sed "s|@TOOL@|$tool|" "$here/Info.plist" > "$app/Contents/Info.plist"
cp /System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/BurningIcon.icns "$app/Contents/Resources/AppIcon.icns"
codesign --force --sign - "$app"
touch "$app"
echo "built $app"
