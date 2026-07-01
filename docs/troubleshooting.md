# Troubleshooting Guide

## Kagent pod is not starting

```bash
kubectl describe pod -l app=kagent -n kagent
kubectl logs -l app=kagent -n kagent --previous
```

Common causes:
- Image not loaded into Kind → re-run `./scripts/update.sh`
- Init container failed to detect host IP → check `kubectl logs` for the `detect-host-ip` init container

## Cannot reach Ollama

Symptom: answers contain `ERROR: Cannot reach Ollama`

1. Verify Ollama is running on the host:
   ```bash
   curl http://localhost:11434/api/tags
   ```

2. Find the correct host IP from inside Kind:
   ```bash
   kubectl exec -it deploy/kagent -n kagent -- sh -c "ip route | awk '/default/ {print \$3}'"
   ```

3. Override the URL manually:
   ```bash
   kubectl set env deployment/kagent OLLAMA_BASE_URL=http://<HOST_IP>:11434 -n kagent
   ```

## kubectl commands fail inside the container

The ServiceAccount token is mounted automatically. Verify RBAC:

```bash
kubectl auth can-i list pods --as=system:serviceaccount:kagent:kagent-sa
```

## Port-forward drops

Re-run:
```bash
kubectl port-forward svc/kagent 8080:8080 -n kagent
```

## Metrics not available

`kubectl top` requires the Metrics Server. Install it:

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
# For Kind (self-signed certs):
kubectl patch deployment metrics-server -n kube-system \
  --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
```

## Slow responses

Ollama response time depends on the model and hardware. Use a smaller model:

```bash
ollama pull mistral
kubectl set env deployment/kagent OLLAMA_MODEL=mistral -n kagent
```

## Testing individual tools locally

```bash
cd kagent-project
export KUBECONFIG=~/.kube/config
python3 -c "from tools.k8s_tools import list_failed_pods; print(list_failed_pods())"
python3 -c "from tools.ollama_client import ask; print(ask('Hello'))"
```
