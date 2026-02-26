#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="pm-app"

docker rm -f "$CONTAINER_NAME"
