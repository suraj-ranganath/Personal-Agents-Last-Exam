#!/usr/bin/env bash
# Materialize the pinned App subtrees, then check their complete file inventories.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG="$(cd "$HERE/.." && pwd)"
ROOT="$(cd "$PKG/../.." && pwd)"
mkdir -p "$PKG/.deps"
stage=$(mktemp -d "$PKG/.deps/.fetch-XXXXXXXX")
trap 'rm -rf "$stage"' EXIT

for app in keelcard freshcart; do
  dest="$PKG/.deps/$app"
  if [[ ! -d "$dest" ]]; then
    pin=$(node -p 'require(process.argv[1])[process.argv[2]].revision' "$PKG/deps.lock.json" "$app")
    url=$(node -p 'require(process.argv[1])[process.argv[2]].source' "$PKG/deps.lock.json" "$app")
    if [[ "$app" == freshcart && -n "${FRESHCART_REPO:-}" ]]; then
      git -C "$ROOT" fetch --no-tags "$FRESHCART_REPO" "$pin"
    elif ! git -C "$ROOT" cat-file -e "$pin^{commit}" 2>/dev/null; then
      git -C "$ROOT" fetch --no-tags "$url" "$pin"
    fi
    git -C "$ROOT" archive "$pin" "apps/$app" | tar -x -C "$stage" --strip-components=1
    node "$HERE/verify-deps.cjs" "$stage/$app"
    mv -T "$stage/$app" "$dest" || [[ -d "$dest" ]]
  fi
done
node "$HERE/verify-deps.cjs"
