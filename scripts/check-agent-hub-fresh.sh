#!/usr/bin/env bash
# Fails if agents/*.py has a newer Git commit than the running agent-hub container start time.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LATEST_PY_COMMIT_TS="$(git -C "$REPO_ROOT" log -1 --format=%ct -- 'agents/*.py' 'agents/**/*.py' 2>/dev/null || echo 0)"
STARTED_AT="$(sudo docker inspect -f '{{.State.StartedAt}}' agent-hub 2>/dev/null || echo "")"

if [[ -z "$STARTED_AT" ]]; then
  echo "FAIL: agent-hub container is not running."
  exit 1
fi

CONTAINER_START_TS="$(date -d "$STARTED_AT" +%s)"

if [[ "$LATEST_PY_COMMIT_TS" -gt "$CONTAINER_START_TS" ]]; then
  echo "STALE: agent-hub started at $STARTED_AT ($CONTAINER_START_TS), older than latest agents/*.py commit ($LATEST_PY_COMMIT_TS)."
  echo "Run: cd $REPO_ROOT/agents && sudo docker compose up -d --build agent-hub"
  exit 1
fi

echo "OK: agent-hub is up to date (started $STARTED_AT >= latest agents/*.py commit)."
