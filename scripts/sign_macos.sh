#!/bin/bash
# Sign a built VideoShadows.app in place, then verify it.
#
#   scripts/sign_macos.sh /path/to/VideoShadows.app
#
# Identity: $CODESIGN_IDENTITY if set ("-" means ad hoc). Otherwise the first valid "Apple Development"
# identity of team $SIGN_TEAM (default MJ53Q33F9P) in the login keychain, else ad hoc.
# This is development signing only; it is not Developer ID signing or notarization.
set -euo pipefail

APP="${1:?usage: sign_macos.sh /path/to/VideoShadows.app}"
TEAM="${SIGN_TEAM:-MJ53Q33F9P}"
[[ -d "$APP/Contents/MacOS" ]] || { echo "Not an app bundle: $APP" >&2; exit 1; }

pick_identity() {
  local hash name
  while read -r hash name; do
    # Only accept a certificate whose subject names the expected team.
    if security find-certificate -a -Z -c "$name" -p 2>/dev/null \
        | openssl x509 -noout -subject 2>/dev/null | grep -q "OU *= *$TEAM"; then
      echo "$hash"
      return 0
    fi
  done < <(security find-identity -v -p codesigning 2>/dev/null \
    | sed -n 's/^ *[0-9][0-9]*) \([0-9A-F]\{40\}\) "\(Apple Development: .*\)"$/\1 \2/p')
  echo "-"
}

IDENTITY="${CODESIGN_IDENTITY:-$(pick_identity)}"
if [[ "$IDENTITY" == "-" ]]; then
  echo "Signing ad hoc (no Apple Development identity for team $TEAM)."
else
  echo "Signing with Apple Development identity $IDENTITY (team $TEAM)."
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENGINE="$APP/Contents/Resources/engine"
if [[ -x "$ENGINE/videoshadows-engine" ]]; then
  # Native app (3.0+): sign every nested Mach-O inside-out with the hardened runtime, then the app.
  # No --deep: each item is signed once, deepest first, with the right entitlements.
  ENGINE_ENT="$ROOT/packaging/native/engine.entitlements"
  APP_ENT="$ROOT/packaging/native/app.entitlements"
  # Quiet unless codesign fails ("replacing existing signature" is expected for every item).
  sign() {
    local out
    out="$(codesign --force --sign "$IDENTITY" --timestamp=none --options runtime "$@" 2>&1)" || { echo "$out" >&2; return 1; }
  }
  count=0
  # Plain Mach-O files (dylibs, .so modules, helper executables), deepest paths first.
  deepest_first() { awk -F/ '{print NF "\t" $0}' | sort -t$'\t' -k1,1nr | cut -f2-; }
  while IFS= read -r file; do
    if file -b "$file" | grep -q 'Mach-O'; then
      if [[ -x "$file" && "$file" != *.dylib && "$file" != *.so ]]; then
        sign --entitlements "$ENGINE_ENT" "$file"
      else
        sign "$file"
      fi
      count=$((count + 1))
    fi
  done < <(find "$ENGINE" -type f | deepest_first)
  # Nested bundles (if any), deepest first.
  while IFS= read -r bundle; do
    sign --entitlements "$ENGINE_ENT" "$bundle"
    count=$((count + 1))
  done < <(find "$ENGINE" -type d \( -name '*.app' -o -name '*.framework' \) | deepest_first)
  sign --entitlements "$ENGINE_ENT" "$ENGINE/videoshadows-engine"
  sign --entitlements "$APP_ENT" "$APP"
  echo "Signed $count nested items with the hardened runtime."
else
  # 2.x Qt app: --deep re-signs the nested frameworks and helper binaries PyInstaller collected. No hardened
  # runtime: the embedded Python loads native extensions, and this is not a notarized build.
  codesign --force --deep --sign "$IDENTITY" --timestamp=none "$APP"
fi
codesign --verify --deep --strict "$APP"
codesign -dv "$APP" 2>&1 | grep -E '^(Identifier|Authority|TeamIdentifier|Signature|CodeDirectory)' || true
echo "Signature verified: $APP"
