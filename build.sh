#!/bin/zsh
# Run from any directory. Override BRANCHVIEW_OUTPUT to stage a release elsewhere.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUTPUT_ROOT="${BRANCHVIEW_OUTPUT:-$(dirname "$SCRIPT_DIR")}"
mkdir -p "$OUTPUT_ROOT"
OUTPUT_ROOT="$(cd "$OUTPUT_ROOT" && pwd)"
APP="$OUTPUT_ROOT/枝图.app"
if [[ -e "$APP" ]] && [[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$APP/Contents/Info.plist" 2>/dev/null || true)" != 'local.zhitu.BranchView' ]]; then
  print -u2 "输出位置已被占用，请先移开同名文件。"
  exit 1
fi
# Sign before copying to a synced Documents folder, where Finder can attach
# com.apple.FinderInfo asynchronously and invalidate strict staging checks.
BUILD="$(mktemp -d "${TMPDIR:-/tmp}/branchview-build.XXXXXX")"
trap 'rm -rf "$BUILD"' EXIT
CONTENTS="$BUILD/枝图.app/Contents"
RESOURCES="$CONTENTS/Resources"
mkdir -p "$CONTENTS/MacOS" "$RESOURCES/web"
cp "$SCRIPT_DIR/native/Info.plist" "$CONTENTS/Info.plist"
cp "$SCRIPT_DIR/native/AppIcon.icns" "$RESOURCES/"
# Only ship the actual program. Session backups and development files stay out.
for file in server.py naming.py reader.py codex_api.py web/index.html web/app.js web/conversation.js web/style.css; do
  cp "$SCRIPT_DIR/$file" "$RESOURCES/$file"
done
swiftc -O -target arm64-apple-macosx13.0 -framework AppKit -framework WebKit \
  "$SCRIPT_DIR/native/Main.swift" -o "$CONTENTS/MacOS/BranchView"
xattr -cr "$BUILD/枝图.app" 2>/dev/null || true
codesign --force --sign - "$BUILD/枝图.app"
codesign --verify --deep --strict "$BUILD/枝图.app"
if [[ -e "$APP" ]]; then
  mv "$APP" "$BUILD/previous.app"
fi
if ! mv "$BUILD/枝图.app" "$APP"; then
  if [[ -e "$BUILD/previous.app" ]]; then mv "$BUILD/previous.app" "$APP"; fi
  exit 1
fi
print "Built $APP"
