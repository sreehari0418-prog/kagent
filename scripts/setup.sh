#!/usr/bin/env bash
# setup.sh — One-shot setup: create Kind cluster, build image, deploy everything
set -euo pipefail

CLUSTER_NAME="${CLUSTER_NAME:-kagent}"
IMAGE_NAME="kagent-monitor:latest"

echo "==> [1/6] Creating Kind cluster: ${CLUSTER_NAME}"
if kind get clusters | grep -q "^${CLUSTER_NAME}$"; then
  echo "    Cluster already exists, skipping."
else
  kind create cluster --name "${CLUSTER_NAME}" --config scripts/kind-config.yaml
fi

echo "==> [2/6] Building Docker image: ${IMAGE_NAME}"
docker build -t "${IMAGE_NAME}" .

echo "==> [3/6] Loading image into Kind"
kind load docker-image "${IMAGE_NAME}" --name "${CLUSTER_NAME}"

echo "==> [4/6] Applying Kubernetes manifests"
kubectl create namespace kagent --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/rbac/serviceaccount.yaml
kubectl apply -f k8s/rbac/clusterrole.yaml
kubectl apply -f k8s/rbac/clusterrolebinding.yaml
kubectl apply -f k8s/agent/configmap.yaml
kubectl apply -f k8s/agent/deployment.yaml

echo "==> [5/6] Deploying test workloads"
kubectl apply -f k8s/workloads/test-workloads.yaml

echo "==> [6/6] Waiting for kagent to be ready"
kubectl rollout status deployment/kagent -n kagent --timeout=120s

echo ""
echo "✅ Setup complete!"
echo ""
echo "Run queries with:"
echo "  kubectl port-forward svc/kagent 8080:8080 -n kagent &"
echo "  curl -s -X POST http://localhost:8080/ask \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"question\": \"Show all failed pods\"}' | jq -r .answer"
