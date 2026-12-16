#!/bin/bash
# Build the native VideoShadows.app: SwiftUI front end + embedded Python engine, signed inside-out.
#
#   scripts/build_native.sh --out <dir> [--build-dir <dir>] [--bundle-id ID] [--reuse-engine] [--no-sign]
#
# Everything is written under --build-dir (default: <out>/build) and --out; nothing goes into the repo.
# Signing: Apple Development identity of team $SIGN_TEAM (default MJ53Q33F9P) if present, else ad hoc
# (see scripts/sign_macos.sh). Use --bundle-id com.shadowfetchstudio.videoshadows.test for test builds so
# they never share preferences or saved state with the real app.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT=""; BUILD=""; BUNDLE_ID="com.shadowfetchstudio.videoshadows"; REUSE_ENGINE=0; SIGN=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --out) OUT="$2"; shift 2 ;;
    --build-dir) BUILD="$2"; shift 2 ;;
    --bundle-id) BUNDLE_ID="$2"; shift 2 ;;
    --reuse-engine) REUSE_ENGINE=1; shift ;;
    --no-sign) SIGN=0; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
[[ -n "$OUT" ]] || { echo "usage: build_native.sh --out <dir> [...]" >&2; exit 2; }
[[ "$(uname -m)" == "arm64" ]] || { echo "Apple silicon only." >&2; exit 1; }
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
BUILD="${BUILD:-$OUT/build}"; mkdir -p "$BUILD"; BUILD="$(cd "$BUILD" && pwd)"
case "$OUT/" in "$ROOT/"*) echo "Refusing to build inside the repository: $OUT" >&2; exit 2 ;; esac

if [[ "$(git -C "$ROOT" rev-parse --is-shallow-repository)" == true ]]; then
    echo "Build numbers require full history. Run git fetch --unshallow first." >&2
    exit 1
fi
PY="$ROOT/.venv/bin/python"
VERSION="$("$PY" -c 'import sys; sys.path.insert(0, "'"$ROOT"'"); from videoshadows import __version__; print(__version__)')"
BUILD_NUMBER="$(git -C "$ROOT" rev-list --count HEAD)"
COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
DIRTY=false; [[ -n "$(git -C "$ROOT" status --porcelain)" ]] && DIRTY=true
echo "VideoShadows $VERSION ($BUILD_NUMBER) — $BUNDLE_ID"

# 1. Engine (PyInstaller onedir, no Qt)
ENGINE_DIST="$BUILD/engine-dist/engine"
if [[ $REUSE_ENGINE -eq 0 || ! -x "$ENGINE_DIST/videoshadows-engine" ]]; then
  echo "• Building engine"
  "$PY" - "$ROOT" "$BUILD" <<'PYEOF'
import json, platform, subprocess, sys
from pathlib import Path
root, build = Path(sys.argv[1]), Path(sys.argv[2])
sys.path[:0] = [str(root), str(root / "scripts")]
from videoshadows import __version__
from third_party import collect
from create_icon import create
create(root, build)
commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip())
(build / "build-info.json").write_text(json.dumps({"version": __version__, "commit": commit, "architecture": platform.machine(),
    "python": platform.python_version(), "ui": "native", "dirty": dirty}, indent=2))
collect(build / "third-party-notices")
PYEOF
  PLAYWRIGHT_BROWSERS_PATH=0 VIDEOSHADOWS_BUILD_DIR="$BUILD" "$PY" -m PyInstaller --clean --noconfirm \
    --workpath "$BUILD/engine-work" --distpath "$BUILD/engine-dist" "$ROOT/packaging/engine.spec" > "$BUILD/engine-build.log" 2>&1 \
    || { tail -40 "$BUILD/engine-build.log"; exit 1; }
else
  echo "• Reusing engine in $ENGINE_DIST"
  [[ -f "$BUILD/VideoShadows.icns" ]] || "$PY" -c 'import sys; sys.path[:0]=["'"$ROOT"'/scripts"]; from create_icon import create; create("'"$ROOT"'", "'"$BUILD"'")'
fi

# 2. Swift app (release, warnings are errors via Package.swift)
echo "• Building Swift app"
swift build -c release --arch arm64 --package-path "$ROOT/macos" --scratch-path "$BUILD/swift" > "$BUILD/swift-build.log" 2>&1 \
  || { tail -40 "$BUILD/swift-build.log"; exit 1; }
BIN="$(swift build -c release --arch arm64 --package-path "$ROOT/macos" --scratch-path "$BUILD/swift" --show-bin-path)/VideoShadows"

# 3. Assemble
echo "• Assembling bundle"
APP="$OUT/VideoShadows.app"
destination="$APP"
mkdir -p "$OUT"
stage="$(mktemp -d "$OUT/.build-app.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
APP="$stage/VideoShadows.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/VideoShadows"
cp "$BUILD/VideoShadows.icns" "$APP/Contents/Resources/VideoShadows.icns"
ditto "$ENGINE_DIST" "$APP/Contents/Resources/engine"
sed -e "s/@BUNDLE_ID@/$BUNDLE_ID/" -e "s/@VERSION@/$VERSION/" -e "s/@BUILD@/$BUILD_NUMBER/" \
  "$ROOT/packaging/native/Info.plist.in" > "$APP/Contents/Info.plist"
printf 'APPL????' > "$APP/Contents/PkgInfo"
plutil -lint "$APP/Contents/Info.plist" >/dev/null
cat > "$APP/Contents/Resources/build-info.json" <<JSON
{"version": "$VERSION", "build": "$BUILD_NUMBER", "commit": "$COMMIT", "dirty": $DIRTY, "bundle_id": "$BUNDLE_ID", "ui": "native"}
JSON

# 4. Sign inside-out and verify
if [[ $SIGN -eq 1 ]]; then
  "$ROOT/scripts/sign_macos.sh" "$APP"
fi
swift "$ROOT/scripts/promote.swift" "$APP" "$destination"
echo "$destination"
