#!/bin/sh
# Usage: sh deploy/deploy.sh IMAGE
# Starts IMAGE, smoke-tests it and restores the previous image if the test fails.
set -eu
cd "$(dirname "$0")/.."
NEW="${1:?usage: sh deploy/deploy.sh IMAGE}"
PY=python3
"$PY" -c '' >/dev/null 2>&1 || PY=python

PREVIOUS="$(docker inspect -f '{{.Image}}' overlap 2>/dev/null || true)"

start() { OVERLAP_IMAGE="$1" docker compose up -d --no-build --force-recreate; }

if start "$NEW" && "$PY" deploy/smoke_test.py; then
    echo "Deployed $NEW"
    exit 0
fi

echo "Deployment of $NEW failed."
docker logs --tail 30 overlap 2>/dev/null || true
if [ -n "$PREVIOUS" ]; then
    echo "Rolling back to the previous image."
    docker tag "$PREVIOUS" overlap:previous
    start overlap:previous
    "$PY" deploy/smoke_test.py && echo "Rollback succeeded."
else
    echo "No previous image to roll back to."
    docker compose down
fi
exit 1
