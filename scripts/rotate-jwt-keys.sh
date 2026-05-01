#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KEY_DIR="${1:-$ROOT/data/keys}"
NEW_KID="${2:-kepler-auth-$(date +%Y%m%d%H%M%S)}"

mkdir -p "$KEY_DIR"

OLD_KEY="$KEY_DIR/ed25519_private.pem"
ARCHIVE_KEY="$KEY_DIR/ed25519_private_${NEW_KID}.pem"

if [ -f "$OLD_KEY" ]; then
  cp "$OLD_KEY" "$ARCHIVE_KEY"
  chmod 400 "$ARCHIVE_KEY"
fi

openssl genpkey -algorithm Ed25519 -out "$OLD_KEY"
chmod 400 "$OLD_KEY"

cat <<EOF
Rotated Auth Server signing key.

Active private key : $OLD_KEY
Archived prior key : ${ARCHIVE_KEY:-<none>}
Suggested new kid  : $NEW_KID

Next steps:
1. Update AUTH_JWT_KEY_ID / GATEWAY expected JWKS consumer rollout.
2. Keep the archived key material available until every outstanding token minted
   under the previous kid has expired.
3. If you need overlapping JWKS publication, extend KeyManager/JWKS serving to
   publish both old and new public keys during the transition window.
EOF
