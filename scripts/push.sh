#!/usr/bin/env bash
# Commit the given paths as the Factory's bot and push to main, retrying when main moved meanwhile.
# Usage: scripts/push.sh "<message>" <path>...   (spec 2026-12-31-github-actions-design.md)
set -euo pipefail
message="$1"
shift
git config user.name "Fábrica (GitHub Actions)"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- "$@"
if git diff --cached --quiet; then
  echo "Nada que guardar"
  exit 0
fi
git commit -q -m "$message"
for attempt in 1 2 3 4 5; do
  if git pull -q --rebase origin main && git push -q origin HEAD:main; then
    echo "Guardado en main (intento $attempt)"
    exit 0
  fi
  sleep $((attempt * 5))
done
echo "No se pudo guardar en main tras 5 intentos" >&2
exit 1
