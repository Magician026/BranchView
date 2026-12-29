#!/bin/zsh
# Fetch the reproducible Apple Silicon Python runtime used by release builds.
# The runtime is intentionally kept out of git and passed to build.sh.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUNTIME_ROOT="${BRANCHVIEW_RUNTIME_ROOT:-$SCRIPT_DIR/build}"
mkdir -p "$RUNTIME_ROOT/uv-cache" "$RUNTIME_ROOT/uv-python"
UV_CACHE_DIR="$RUNTIME_ROOT/uv-cache" \
UV_PYTHON_INSTALL_DIR="$RUNTIME_ROOT/uv-python" \
uv python install cpython-3.14.4-macos-aarch64-none
RUNTIME="$RUNTIME_ROOT/uv-python/cpython-3.14.4-macos-aarch64-none"

curl --fail --location --silent --show-error \
  'https://raw.githubusercontent.com/python/cpython/v3.14.4/LICENSE' \
  --output "$RUNTIME/PYTHON-LICENSE.txt"
EXPECTED_LICENSE_SHA256="b0e25a78cffb43f4d92de8b61ccfa1f1f98ecbc22330b54b5251e7b6ba010231"
ACTUAL_LICENSE_SHA256="$(shasum -a 256 "$RUNTIME/PYTHON-LICENSE.txt" | awk '{print $1}')"
[[ "$ACTUAL_LICENSE_SHA256" == "$EXPECTED_LICENSE_SHA256" ]] || {
  print -u2 "CPython license checksum mismatch"; exit 1
}

# uv's managed copy carries an absolute install name for libpython. Rewrite it
# before packaging so the app remains movable after download and extraction.
install_name_tool -id '@rpath/libpython3.14.dylib' "$RUNTIME/lib/libpython3.14.dylib"
if ! otool -l "$RUNTIME/bin/python3.14" | grep -F '@loader_path/../lib' >/dev/null; then
  install_name_tool -add_rpath '@loader_path/../lib' "$RUNTIME/bin/python3.14"
fi

# BranchView uses the standard library and compression.zstd only. pip, headers,
# Tk, and precompiled caches are not part of the app's runtime surface.
rm -rf "$RUNTIME/lib/python3.14/site-packages" "$RUNTIME/include" \
       "$RUNTIME/lib/tcl9" "$RUNTIME/lib/tcl9.0" "$RUNTIME/lib/tk9.0" \
       "$RUNTIME/lib/itcl4.3.5" "$RUNTIME/lib/thread3.0.4" "$RUNTIME/lib/pkgconfig" \
       "$RUNTIME/share"
find "$RUNTIME" -type d -name __pycache__ -prune -exec rm -rf {} +
rm -f "$RUNTIME/lib/python3.14/_sysconfigdata__darwin_darwin.py" \
      "$RUNTIME/lib/python3.14/_sysconfig_vars__darwin_darwin.json"
rm -f "$RUNTIME/bin/pip" "$RUNTIME/bin/pip3" "$RUNTIME/bin/pip3.14" \
      "$RUNTIME/bin/idle3" "$RUNTIME/bin/idle3.14" "$RUNTIME/bin/pydoc3" \
      "$RUNTIME/bin/pydoc3.14" "$RUNTIME/bin/python3-config" "$RUNTIME/bin/python3.14-config"

print "Runtime: $RUNTIME"
print "Build: BRANCHVIEW_PYTHON_RUNTIME=\"$RUNTIME\" BRANCHVIEW_REQUIRE_RUNTIME=1 $SCRIPT_DIR/build.sh"
