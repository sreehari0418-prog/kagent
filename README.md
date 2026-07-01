# Kagent — Kubernetes AI Monitoring Agent

An AI-powered Kubernetes monitoring agent that runs inside a local Kind cluster,
uses the Kubernetes API to collect cluster data, and sends it to a locally hosted
Ollama model for natural-language analysis.

---

## Architecture

```
User (curl / script)
        │
        ▼
  Kagent HTTP API  (port 8080, inside Kind)
        │
        ├──► Kubernetes API Server  (read-only RBAC)
        │         └── Pods, Deployments, Events, Logs, Metrics …
        │
        └──► Ollama on host machine  (http://<HOST_IP>:11434)
                  └── llama3.2 / mistral
```

The init container auto-detects the host IP via the default route so Kagent
can always reach Ollama on Linux (where `host.docker.internal` is unavailable).

---

## Prerequisites

| Tool | Version |
|------|---------|
| Docker | ≥ 24 |
| Kind | ≥ 0.22 |
| kubectl | ≥ 1.28 |
| Ollama | ≥ 0.1 |
| Python | ≥ 3.12 (for local dev only) |

---

## Quick Start

### 1. Start Ollama with a model

```bash
ollama serve &          # if not already running
ollama pull llama3.2    # or: ollama pull mistral
```

### 2. Run the one-shot setup

```bash
./scripts/setup.sh
```

This will:
- Create a 3-node Kind cluster
- Build the `kagent-monitor:latest` Docker image
- Load it into Kind
- Apply all Kubernetes manifests
- Deploy test workloads

### 3. Ask questions

```bash
# Port-forward (keep this running in a separate terminal)
kubectl port-forward svc/kagent 8080:8080 -n kagent

# Ask a question
./scripts/ask.sh "Why is my nginx pod restarting?"
./scripts/ask.sh "Show all failed pods"
./scripts/ask.sh "Give me today's cluster health report"
```

Or use curl directly:

```bash
curl -s -X POST http://localhost:8080/ask \
  -H 'Content-Type: application/json' \
  -d '{"question": "Which pod is consuming the most memory?"}' \
  | jq -r .answer
```

---

## Project Structure

```
kagent-project/
├── Dockerfile
├── main.py                        # HTTP server entrypoint
├── tools/
│   ├── __init__.py
│   ├── agent.py                   # Intent router + prompt builder
│   ├── k8s_tools.py               # Kubernetes data collection
│   └── ollama_client.py           # Ollama HTTP wrapper
├── k8s/
│   ├── rbac/
│   │   ├── serviceaccount.yaml
│   │   ├── clusterrole.yaml
│   │   └── clusterrolebinding.yaml
│   ├── agent/
│   │   ├── configmap.yaml
│   │   └── deployment.yaml
│   └── workloads/
│       └── test-workloads.yaml
├── scripts/
│   ├── kind-config.yaml
│   ├── setup.sh
│   ├── update.sh
│   ├── ask.sh
│   └── teardown.sh
├── docs/
│   └── troubleshooting.md
└── README.md
```

---

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| GET | `/healthz` | Liveness/readiness probe |
| POST | `/ask` | `{"question": "..."}` → Markdown answer |
| GET | `/health-report` | Full AI-generated cluster health report |

---

## Configuration

All configuration is in `k8s/agent/configmap.yaml`:

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Ollama endpoint (overridden by init container on Linux) |
| `OLLAMA_MODEL` | `llama3.2` | Model name |
| `LOG_LEVEL` | `INFO` | Python log level |

To use a different host IP manually:

```bash
kubectl set env deployment/kagent OLLAMA_BASE_URL=http://192.168.1.100:11434 -n kagent
```

---

## Example Prompts

```
"Why is my nginx pod restarting?"
"Show all failed pods."
"Which pod is consuming the most memory?"
"Why is my deployment unavailable?"
"Explain recent cluster events."
"Which node has the highest CPU usage?"
"Show unhealthy workloads."
"Give me today's cluster health report."
"Are there any ImagePullBackOff errors?"
"Which pods are in CrashLoopBackOff?"
"Are there any OOMKilled containers?"
"List all pending pods and explain why they are stuck."
```

---

## Response Format

Every answer follows this Markdown structure:

```markdown
## Problem Summary
…

## Evidence
…

## Root Cause
…

## Recommended Fix
…

## Confidence
High / Medium / Low
```

---

## Updating the Agent

After modifying Python code:

```bash
./scripts/update.sh
```

---

## Teardown

```bash
./scripts/teardown.sh
```

---

## Screenshots

![Kagent UI](docs/screenshots/screenshot1.png)
![Kagent UI](docs/screenshots/screenshot2.png)
![Kagent UI](docs/screenshots/screenshot3.png)
![Kagent UI](docs/screenshots/screenshot4.png)

---

## Extending to Amazon EKS

1. Push the image to Amazon ECR:
   ```bash
   aws ecr get-login-password | docker login --username AWS --password-stdin <account>.dkr.ecr.<region>.amazonaws.com
   docker tag kagent-monitor:latest <account>.dkr.ecr.<region>.amazonaws.com/kagent-monitor:latest
   docker push <account>.dkr.ecr.<region>.amazonaws.com/kagent-monitor:latest
   ```
2. Update `deployment.yaml` image reference and set `imagePullPolicy: Always`.
3. Replace `OLLAMA_BASE_URL` with your Ollama endpoint (EC2, Bedrock, or SageMaker).
4. Apply the same RBAC manifests — they are cluster-agnostic.
