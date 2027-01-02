#!/usr/bin/env bash
# Auto-deploy script for vacuumadapter.com (cleantec container only).
# Checks origin/main for new commits, pulls fast-forward, rebuilds and
# restarts ONLY the `cleantec` service, waits for Docker healthcheck, and
# automatically rolls back to the previous image/commit if healthcheck fails.
#
# Usage:
#   scripts/auto-deploy.sh            # deploy only if origin/main changed
#   scripts/auto-deploy.sh --force    # rebuild & restart even if up to date
#   scripts/auto-deploy.sh --dry-run  # check for updates without deploying

set -euo pipefail

REPO_DIR="${REPO_DIR:-/opt/cleantec}"
BRANCH="${BRANCH:-main}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.server.yml}"
SERVICE_NAME="${SERVICE_NAME:-cleantec}"
CONTAINER_NAME="${CONTAINER_NAME:-cleantec}"
IMAGE_NAME="${IMAGE_NAME:-cleantec:local}"
PREV_IMAGE_NAME="${PREV_IMAGE_NAME:-cleantec:previous}"
LOCK_FILE="${LOCK_FILE:-/run/cleantec-autodeploy.lock}"
HEALTH_TIMEOUT_SECONDS="${HEALTH_TIMEOUT_SECONDS:-75}"

FORCE=0
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1 ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

log() {
  printf '%s [cleantec-autodeploy] %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$*"
}

# Prevent overlapping runs
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  log "Another deploy is already in progress; exiting."
  exit 0
fi

cd "$REPO_DIR"

LOCAL_SHA="$(git rev-parse HEAD)"
REMOTE_LINE="$(git ls-remote origin "refs/heads/${BRANCH}")"
REMOTE_SHA="$(printf '%s\n' "$REMOTE_LINE" | awk '{print $1}')"

if [[ -z "$REMOTE_SHA" ]]; then
  log "ERROR: Could not resolve origin/${BRANCH} via git ls-remote."
  exit 1
fi

if [[ "$LOCAL_SHA" == "$REMOTE_SHA" && "$FORCE" -eq 0 ]]; then
  exit 0
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
  log "DRY RUN: Update available ${LOCAL_SHA:0:7} -> ${REMOTE_SHA:0:7} on origin/${BRANCH}."
  exit 0
fi

# Refuse to overwrite uncommitted changes to tracked files
if ! git diff --quiet || ! git diff --cached --quiet; then
  log "ERROR: Tracked files in ${REPO_DIR} have local modifications; aborting auto-deploy."
  exit 1
fi

log "Deploying update ${LOCAL_SHA:0:7} -> ${REMOTE_SHA:0:7} (force=${FORCE})..."

# Snapshot current image for instant rollback if needed
HAS_PREV_IMAGE=0
if docker image inspect "$IMAGE_NAME" >/dev/null 2>&1; then
  docker tag "$IMAGE_NAME" "$PREV_IMAGE_NAME"
  HAS_PREV_IMAGE=1
fi

rollback() {
  local reason="$1"
  log "ROLLBACK triggered: ${reason}"
  git reset --hard "$LOCAL_SHA" >/dev/null 2>&1 || true
  if [[ "$HAS_PREV_IMAGE" -eq 1 ]]; then
    docker tag "$PREV_IMAGE_NAME" "$IMAGE_NAME" || true
    docker compose -f "$COMPOSE_FILE" up -d --no-deps --no-build "$SERVICE_NAME" || true
    log "Restored previous image (${LOCAL_SHA:0:7}) for ${CONTAINER_NAME}."
  fi
}

# Fetch and fast-forward pull
if ! git fetch --quiet origin "$BRANCH" || ! git merge --ff-only "origin/${BRANCH}"; then
  log "ERROR: Fast-forward pull of origin/${BRANCH} failed; leaving live container untouched."
  exit 1
fi

NEW_SHA="$(git rev-parse HEAD)"

# Build new image BEFORE touching the running container
log "Building Docker image for ${SERVICE_NAME} at ${NEW_SHA:0:7}..."
if ! docker compose -f "$COMPOSE_FILE" build "$SERVICE_NAME"; then
  rollback "Docker build failed at ${NEW_SHA:0:7}"
  exit 1
fi

# Recreate ONLY the cleantec service (never other containers)
log "Recreating container ${CONTAINER_NAME}..."
if ! docker compose -f "$COMPOSE_FILE" up -d --no-deps "$SERVICE_NAME"; then
  rollback "docker compose up failed at ${NEW_SHA:0:7}"
  exit 1
fi

# Wait for Docker healthcheck to pass
deadline=$((SECONDS + HEALTH_TIMEOUT_SECONDS))
status="unknown"
while (( SECONDS < deadline )); do
  state="$(docker inspect --format '{{.State.Status}}' "$CONTAINER_NAME" 2>/dev/null || echo missing)"
  status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$CONTAINER_NAME" 2>/dev/null || echo unknown)"
  if [[ "$state" == "running" && ( "$status" == "healthy" || "$status" == "none" ) ]]; then
    log "SUCCESS: ${CONTAINER_NAME} is running (${status}) on commit ${NEW_SHA:0:7}."
    exit 0
  fi
  if [[ "$state" == "exited" || "$state" == "dead" || "$status" == "unhealthy" ]]; then
    break
  fi
  sleep 2
done

log "ERROR: ${CONTAINER_NAME} failed healthcheck (status=${status}). Recent logs:"
docker logs --tail 40 "$CONTAINER_NAME" 2>&1 || true
rollback "Healthcheck failed (status=${status}) at ${NEW_SHA:0:7}"
exit 1
