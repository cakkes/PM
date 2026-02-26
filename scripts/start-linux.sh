#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="pm-app"
CONTAINER_NAME="pm-app"

docker build -t "$IMAGE_NAME" .
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
docker run -d --name "$CONTAINER_NAME" -p 8000:8000 --env-file .env "$IMAGE_NAME"
