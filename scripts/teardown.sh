#!/usr/bin/env bash
# teardown.sh — Delete the Kind cluster and clean up
set -euo pipefail
CLUSTER_NAME="${CLUSTER_NAME:-kagent}"
kind delete cluster --name "${CLUSTER_NAME}"
echo "✅ Cluster '${CLUSTER_NAME}' deleted."
