#!/usr/bin/env bash
# update.sh — Rebuild image and rolling-restart the deployment
set -euo pipefail

CLUSTER_NAME="${CLUSTER_NAME:-kagent}"
IMAGE_NAME="kagent-monitor:latest"

echo "==> Rebuilding image"
docker build -t "${IMAGE_NAME}" .

echo "==> Loading into Kind"
kind load docker-image "${IMAGE_NAME}" --name "${CLUSTER_NAME}"

echo "==> Rolling restart"
kubectl rollout restart deployment/kagent -n kagent
kubectl rollout status deployment/kagent -n kagent --timeout=60s

echo "✅ Update complete"
