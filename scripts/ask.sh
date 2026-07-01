#!/usr/bin/env bash
# ask.sh — Send a question to the running Kagent agent
# Usage: ./scripts/ask.sh "Why is my nginx pod restarting?"
set -euo pipefail

QUESTION="${1:-Give me today's cluster health report}"
PORT="${PORT:-8080}"

# Start port-forward if not already running
if ! lsof -i ":${PORT}" &>/dev/null 2>&1; then
  echo "Starting port-forward on :${PORT}..."
  kubectl port-forward svc/kagent "${PORT}:8080" -n kagent &
  PF_PID=$!
  sleep 2
  trap "kill ${PF_PID} 2>/dev/null" EXIT
fi

curl -s -X POST "http://localhost:${PORT}/ask" \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"${QUESTION}\"}" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(data.get('answer', data.get('error', 'No response')))
"
