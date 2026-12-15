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

# --deep re-signs the nested frameworks and helper binaries PyInstaller collected. No hardened runtime:
# the embedded Python loads unsigned-by-Apple native extensions, and this is not a notarized build.
codesign --force --deep --sign "$IDENTITY" --timestamp=none "$APP"
codesign --verify --deep --strict "$APP"
codesign -dv "$APP" 2>&1 | grep -E '^(Identifier|Authority|TeamIdentifier|Signature)=' || true
echo "Signature verified: $APP"
