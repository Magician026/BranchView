#!/bin/zsh
# Run from any directory. Override BRANCHVIEW_OUTPUT to stage a release elsewhere.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUTPUT_ROOT="${BRANCHVIEW_OUTPUT:-$(dirname "$SCRIPT_DIR")}"
mkdir -p "$OUTPUT_ROOT"
OUTPUT_ROOT="$(cd "$OUTPUT_ROOT" && pwd)"
APP_NAME="${BRANCHVIEW_APP_NAME:-BranchView.app}"
APP="$OUTPUT_ROOT/$APP_NAME"
if [[ -e "$APP" ]] && [[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$APP/Contents/Info.plist" 2>/dev/null || true)" != 'local.zhitu.BranchView' ]]; then
  print -u2 "Output path is occupied by another app bundle."
  exit 1
fi
# Sign before copying to a synced Documents folder, where Finder can attach
# com.apple.FinderInfo asynchronously and invalidate strict staging checks.
BUILD="$(mktemp -d "${TMPDIR:-/tmp}/branchview-build.XXXXXX")"
trap 'rm -rf "$BUILD"' EXIT
CONTENTS="$BUILD/$APP_NAME/Contents"
RESOURCES="$CONTENTS/Resources"
mkdir -p "$CONTENTS/MacOS" "$RESOURCES/web"
cp "$SCRIPT_DIR/native/Info.plist" "$CONTENTS/Info.plist"
cp "$SCRIPT_DIR/native/AppIcon.icns" "$SCRIPT_DIR/LICENSE" "$RESOURCES/"
mkdir -p "$RESOURCES/en.lproj" "$RESOURCES/zh-Hans.lproj"
cp "$SCRIPT_DIR/native/en.lproj/InfoPlist.strings" "$RESOURCES/en.lproj/"
cp "$SCRIPT_DIR/native/zh-Hans.lproj/InfoPlist.strings" "$RESOURCES/zh-Hans.lproj/"
cp "$SCRIPT_DIR/native/en.lproj/Localizable.strings" "$RESOURCES/en.lproj/"
cp "$SCRIPT_DIR/native/zh-Hans.lproj/Localizable.strings" "$RESOURCES/zh-Hans.lproj/"
# Only ship the actual program. Session backups and development files stay out.
for file in server.py naming.py reader.py codex_api.py web/index.html web/app.js web/conversation.js web/i18n.js web/style.css; do
  cp "$SCRIPT_DIR/$file" "$RESOURCES/$file"
done
RUNTIME_SOURCE="${BRANCHVIEW_PYTHON_RUNTIME:-$SCRIPT_DIR/runtime/python}"
if [[ -d "$RUNTIME_SOURCE" ]]; then
  mkdir -p "$RESOURCES/runtime"
  ditto "$RUNTIME_SOURCE" "$RESOURCES/runtime"
  ditto "$SCRIPT_DIR/runtime/licenses" "$RESOURCES/runtime/licenses"
  "$RESOURCES/runtime/bin/python3.14" -IB -c 'from compression import zstd; import sqlite3, urllib.request'
  find "$RESOURCES/runtime" -type d -name __pycache__ -prune -exec rm -rf {} +
  rm -rf "$RESOURCES/runtime/lib/pkgconfig"
  rm -f "$RESOURCES/runtime/lib/python3.14/_sysconfigdata__darwin_darwin.py" \
        "$RESOURCES/runtime/lib/python3.14/_sysconfig_vars__darwin_darwin.json"
  while IFS= read -r -d '' link; do
    target="$(readlink "$link")"
    case "$target" in
      /*) print -u2 "Runtime contains an absolute symlink: $link"; exit 1 ;;
    esac
  done < <(find "$RESOURCES/runtime" -type l -print0)
  if [[ -f "$SCRIPT_DIR/runtime/README.md" ]]; then
    cp "$SCRIPT_DIR/runtime/README.md" "$RESOURCES/runtime/BRANCHVIEW_RUNTIME_NOTICE.md"
  fi
elif [[ "${BRANCHVIEW_REQUIRE_RUNTIME:-0}" == "1" ]]; then
  print -u2 "Bundled Python runtime not found at $RUNTIME_SOURCE"
  exit 1
fi
swiftc -O -target arm64-apple-macosx13.0 -framework AppKit -framework WebKit \
  "$SCRIPT_DIR/native/Main.swift" -o "$CONTENTS/MacOS/BranchView"
xattr -cr "$BUILD/$APP_NAME" 2>/dev/null || true
codesign --force --sign - "$BUILD/$APP_NAME"
codesign --verify --deep --strict "$BUILD/$APP_NAME"
if [[ -e "$APP" ]]; then
  mv "$APP" "$BUILD/previous.app"
fi
if ! mv "$BUILD/$APP_NAME" "$APP"; then
  if [[ -e "$BUILD/previous.app" ]]; then mv "$BUILD/previous.app" "$APP"; fi
  exit 1
fi
print "Built $APP"
