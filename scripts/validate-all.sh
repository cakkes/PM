#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

RUN_DOCKER_SMOKE=1
RUN_E2E=1
RUN_LIVE_AI=0
KEEP_DOCKER=0
START_SCRIPT="./scripts/start-linux.sh"
STOP_SCRIPT="./scripts/stop-linux.sh"

print_usage() {
  cat <<'EOF'
Usage: ./scripts/validate-all.sh [options]

Runs end-to-end project validation:
- prerequisite checks
- Docker smoke checks (health + board endpoint)
- backend tests
- frontend unit tests + lint
- Playwright E2E
- optional live OpenRouter integration check

Options:
  --no-docker     Skip Docker smoke checks/start-stop.
  --no-e2e        Skip Playwright E2E tests.
  --live-ai       Run live OpenRouter checks (requires OPENROUTER_API_KEY in .env).
  --keep-docker   Leave Docker container running after validation.
  -h, --help      Show this help message.
EOF
}

log_step() {
  printf "\n==> %s\n" "$1"
}

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

wait_for_url() {
  local url="$1"
  local timeout_seconds="$2"
  local start_ts
  start_ts="$(date +%s)"

  while true; do
    if curl -sS "$url" >/dev/null 2>&1; then
      return 0
    fi

    if (( "$(date +%s)" - start_ts >= timeout_seconds )); then
      echo "Timed out waiting for $url" >&2
      return 1
    fi

    sleep 1
  done
}

for arg in "$@"; do
  case "$arg" in
    --no-docker)
      RUN_DOCKER_SMOKE=0
      ;;
    --no-e2e)
      RUN_E2E=0
      ;;
    --live-ai)
      RUN_LIVE_AI=1
      ;;
    --keep-docker)
      KEEP_DOCKER=1
      ;;
    -h|--help)
      print_usage
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      print_usage
      exit 1
      ;;
  esac
done

case "$(uname -s)" in
  Darwin)
    START_SCRIPT="./scripts/start-mac.sh"
    STOP_SCRIPT="./scripts/stop-mac.sh"
    ;;
  Linux)
    START_SCRIPT="./scripts/start-linux.sh"
    STOP_SCRIPT="./scripts/stop-linux.sh"
    ;;
esac

log_step "Checking required commands"
require_command python3
require_command node
require_command npm
require_command curl
if [[ "$RUN_DOCKER_SMOKE" -eq 1 ]]; then
  require_command docker
fi

python3 --version
node -v
npm -v
if [[ "$RUN_DOCKER_SMOKE" -eq 1 ]]; then
  docker --version
fi

if [[ ! -x ".venv/bin/pytest" ]]; then
  echo "Missing .venv pytest at .venv/bin/pytest. Install backend deps first." >&2
  exit 1
fi

if [[ "$RUN_DOCKER_SMOKE" -eq 1 ]]; then
  log_step "Starting Docker app"
  "$START_SCRIPT"

  cleanup() {
    if [[ "$KEEP_DOCKER" -eq 0 ]]; then
      log_step "Stopping Docker app"
      "$STOP_SCRIPT"
    fi
  }
  trap cleanup EXIT

  log_step "Waiting for API health endpoint"
  wait_for_url "http://127.0.0.1:8000/api/health" 90

  log_step "Running Docker smoke API checks"
  health_json="$(curl -sS http://127.0.0.1:8000/api/health)"
  board_json="$(curl -sS http://127.0.0.1:8000/api/board)"
  [[ "$health_json" == *'"status":"ok"'* ]] || {
    echo "Health check failed: $health_json" >&2
    exit 1
  }
  [[ "$board_json" == *'"schema_version"'* ]] || {
    echo "Board response missing schema_version: $board_json" >&2
    exit 1
  }

  if [[ "$RUN_LIVE_AI" -eq 1 ]]; then
    log_step "Running live AI smoke check via /api/ai/test"
    if [[ ! -f ".env" ]]; then
      echo "Missing .env file for live AI check." >&2
      exit 1
    fi
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
    ai_json="$(curl -sS -X POST http://127.0.0.1:8000/api/ai/test -H 'content-type: application/json' -d '{"prompt":"2+2"}')"
    [[ "$ai_json" == *'"response"'* ]] || {
      echo "AI smoke check failed: $ai_json" >&2
      exit 1
    }
  fi
fi

log_step "Running backend tests"
.venv/bin/pytest -q backend/tests

if [[ "$RUN_LIVE_AI" -eq 1 ]]; then
  log_step "Running live OpenRouter integration test"
  if [[ ! -f ".env" ]]; then
    echo "Missing .env file for live AI integration test." >&2
    exit 1
  fi
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
  RUN_OPENROUTER_INTEGRATION=1 .venv/bin/pytest -q backend/tests/test_ai.py -k live
fi

log_step "Running frontend unit tests"
npm --prefix frontend run test:unit

log_step "Running frontend lint"
npm --prefix frontend run lint

if [[ "$RUN_E2E" -eq 1 ]]; then
  log_step "Running Playwright E2E tests"
  if [[ "$RUN_DOCKER_SMOKE" -eq 1 ]]; then
    PLAYWRIGHT_BASE_URL="${PLAYWRIGHT_BASE_URL:-http://127.0.0.1:8000}" \
      npm --prefix frontend run test:e2e
  else
    npm --prefix frontend run test:e2e
  fi
fi

log_step "Validation completed successfully"
