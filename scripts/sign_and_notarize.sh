#!/bin/zsh
# Optional maintainer-only signing flow. This script never discovers, creates,
# or prints credentials and never runs unless invoked explicitly.
set -euo pipefail

APP_PATH="${1:-}"
if [[ -z "$APP_PATH" || ! -d "$APP_PATH" ]]; then
  print -u2 "Usage: $0 /path/to/BranchView.app"
  exit 64
fi
if [[ -z "${SIGNING_IDENTITY:-}" ]]; then
  print -u2 "Set SIGNING_IDENTITY to an existing Developer ID Application identity."
  exit 78
fi

# Sign each nested Mach-O before sealing the outer bundle. Hardened runtime
# library validation requires matching identities on Python and its dylibs.
RUNTIME="$APP_PATH/Contents/Resources/runtime"
if [[ -d "$RUNTIME" ]]; then
  while IFS= read -r -d '' binary; do
    codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" "$binary"
  done < <(find "$RUNTIME" -type f \( -name '*.dylib' -o -name '*.so' -o -name python3.14 \) -print0)
fi
codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" "$APP_PATH"
codesign --verify --strict --deep --verbose=2 "$APP_PATH"

if [[ -z "${NOTARY_PROFILE:-}" ]]; then
  print "Signed and verified. Set NOTARY_PROFILE to an existing notarytool keychain profile to submit."
  exit 0
fi

ZIP_PATH="${APP_PATH%.app}-notarization.zip"
ditto -c -k --norsrc --keepParent "$APP_PATH" "$ZIP_PATH"
xcrun notarytool submit "$ZIP_PATH" --keychain-profile "$NOTARY_PROFILE" --wait
xcrun stapler staple "$APP_PATH"
xcrun stapler validate "$APP_PATH"
codesign --verify --strict --deep --verbose=2 "$APP_PATH"
print "Notarized and stapled: $APP_PATH"
