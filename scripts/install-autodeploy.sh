#!/usr/bin/env bash
# Install and enable the cleantec-autodeploy systemd service & 1-minute timer.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
chmod +x "${REPO_DIR}/scripts/auto-deploy.sh" "${REPO_DIR}/scripts/install-autodeploy.sh"

install -m 0644 "${REPO_DIR}/scripts/systemd/cleantec-autodeploy.service" /etc/systemd/system/cleantec-autodeploy.service
install -m 0644 "${REPO_DIR}/scripts/systemd/cleantec-autodeploy.timer" /etc/systemd/system/cleantec-autodeploy.timer

systemctl daemon-reload
systemctl enable --now cleantec-autodeploy.timer
systemctl status --no-pager cleantec-autodeploy.timer
