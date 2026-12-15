#!/bin/bash
# Build (or take) VideoShadows.app, sign it, and install it with a staged copy and a swap.
#
#   scripts/install.sh                      # build the native app (Release), sign, install to /Applications
#   scripts/install.sh --app path/VideoShadows.app
#   INSTALL_DIR=~/Applications scripts/install.sh --force
#
# Options:
#   --app PATH   install this already-built bundle instead of building one
#   --qt         build the deprecated 2.x Qt app instead of the native app
#   --force      replace the installed copy even while it is running
#   --no-sign    keep the bundle's current signature
# Environment:
#   INSTALL_DIR  destination folder (default /Applications)
#   BUILD_ROOT   where a fresh build is written (default: a new temporary folder)
#   CODESIGN_IDENTITY / SIGN_TEAM   see scripts/sign_macos.sh
#
# Only the application bundle is written. User data (~/Library/Application Support/VideoShadows,
# preferences, the VideoBot library) is never read, moved or deleted, and the Dock is not changed.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_NAME="VideoShadows.app"
BUNDLE_ID="com.shadowfetchstudio.videoshadows"
INSTALL_DIR="${INSTALL_DIR:-/Applications}"
APP="" FORCE=0 SIGN=1 QT=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --app) APP="${2:?--app needs a path}"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --qt) QT=1; shift ;;
    --no-sign) SIGN=0; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

DEST="$INSTALL_DIR/$APP_NAME"
PREVIOUS="$DEST.previous"
STAGE="$INSTALL_DIR/.$APP_NAME.staging-$$"

if [[ -z "$APP" ]]; then
  BUILD_ROOT="${BUILD_ROOT:-$(mktemp -d "${TMPDIR:-/tmp}/videoshadows-build.XXXXXX")}"
  PYTHON="$ROOT/.venv/bin/python"
  [[ -x "$PYTHON" ]] || PYTHON="$(command -v python3)"
  echo "Building Release into $BUILD_ROOT"
  if [[ $QT -eq 1 ]]; then
    "$PYTHON" "$ROOT/scripts/build.py" --build-dir "$BUILD_ROOT/build" --dist-dir "$BUILD_ROOT/dist"
  else
    # Signed below, in the staging copy.
    "$ROOT/scripts/build_native.sh" --out "$BUILD_ROOT/dist" --build-dir "$BUILD_ROOT/build" --no-sign
  fi
  APP="$BUILD_ROOT/dist/$APP_NAME"
fi
[[ -d "$APP/Contents/MacOS" ]] || { echo "No app bundle at $APP" >&2; exit 1; }
id="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$APP/Contents/Info.plist")"
[[ "$id" == "$BUNDLE_ID" ]] || { echo "Refusing to install $id (expected $BUNDLE_ID)" >&2; exit 1; }

# The app, its embedded engine and any download workers all run from inside the bundle.
if pgrep -f "$DEST/Contents/" >/dev/null 2>&1; then
  if [[ $FORCE -eq 0 ]]; then
    echo "VideoShadows is running from $DEST. Quit it first, or pass --force." >&2
    exit 3
  fi
  echo "Replacing a running copy (--force). Relaunch VideoShadows afterwards."
fi

mkdir -p "$INSTALL_DIR"
# Recover from an interrupted earlier install before doing anything else.
if [[ -d "$PREVIOUS" && ! -e "$DEST" ]]; then
  echo "Restoring $DEST from an interrupted install."
  mv "$PREVIOUS" "$DEST"
fi

cleanup() { rm -rf "$STAGE"; }
trap cleanup EXIT

echo "Staging $APP_NAME"
ditto "$APP" "$STAGE"
if [[ $SIGN -eq 1 ]]; then
  "$ROOT/scripts/sign_macos.sh" "$STAGE"
else
  codesign --verify --deep --strict "$STAGE"
fi

# Swap: keep the installed copy as .previous until the new one is in place and verified.
rm -rf "$PREVIOUS"
if [[ -e "$DEST" ]]; then
  mv "$DEST" "$PREVIOUS"
fi
if ! mv "$STAGE" "$DEST" || ! codesign --verify --deep --strict "$DEST"; then
  echo "Install failed; restoring the previous copy." >&2
  rm -rf "$DEST"
  [[ -d "$PREVIOUS" ]] && mv "$PREVIOUS" "$DEST"
  exit 1
fi
rm -rf "$PREVIOUS"
version="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$DEST/Contents/Info.plist")"
echo "Installed VideoShadows $version at $DEST"
