"""
k8s_tools.py — Read-only Kubernetes data collection tools.
Each function returns plain text suitable for feeding into an LLM prompt.
"""
from __future__ import annotations

import subprocess
import json
from typing import Optional


def _run(cmd: list[str]) -> str:
    """Run a kubectl command and return stdout, or an error string."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30
        )
        return result.stdout.strip() or result.stderr.strip()
    except subprocess.TimeoutExpired:
        return "ERROR: command timed out"
    except Exception as e:
        return f"ERROR: {e}"


# ── Cluster overview ──────────────────────────────────────────────────────────

def list_namespaces() -> str:
    return _run(["kubectl", "get", "namespaces", "-o", "wide"])


def get_nodes() -> str:
    return _run(["kubectl", "get", "nodes", "-o", "wide"])


def get_node_metrics() -> str:
    return _run(["kubectl", "top", "nodes"])


# ── Pods ──────────────────────────────────────────────────────────────────────

def list_pods(namespace: str = "--all-namespaces") -> str:
    if namespace == "--all-namespaces":
        return _run(["kubectl", "get", "pods", "--all-namespaces", "-o", "wide"])
    return _run(["kubectl", "get", "pods", "-n", namespace, "-o", "wide"])


def describe_pod(pod: str, namespace: str = "default") -> str:
    return _run(["kubectl", "describe", "pod", pod, "-n", namespace])


def get_pod_logs(pod: str, namespace: str = "default", tail: int = 100) -> str:
    return _run([
        "kubectl", "logs", pod, "-n", namespace,
        f"--tail={tail}", "--previous=false"
    ])


def get_pod_logs_previous(pod: str, namespace: str = "default") -> str:
    """Fetch logs from the previous (crashed) container instance."""
    return _run(["kubectl", "logs", pod, "-n", namespace, "--previous"])


def get_pod_metrics() -> str:
    return _run(["kubectl", "top", "pods", "--all-namespaces"])


# ── Workloads ─────────────────────────────────────────────────────────────────

def list_deployments(namespace: str = "--all-namespaces") -> str:
    if namespace == "--all-namespaces":
        return _run(["kubectl", "get", "deployments", "--all-namespaces", "-o", "wide"])
    return _run(["kubectl", "get", "deployments", "-n", namespace, "-o", "wide"])


def describe_deployment(name: str, namespace: str = "default") -> str:
    return _run(["kubectl", "describe", "deployment", name, "-n", namespace])


def list_daemonsets(namespace: str = "--all-namespaces") -> str:
    ns_flag = ["--all-namespaces"] if namespace == "--all-namespaces" else ["-n", namespace]
    return _run(["kubectl", "get", "daemonsets"] + ns_flag + ["-o", "wide"])


def list_statefulsets(namespace: str = "--all-namespaces") -> str:
    ns_flag = ["--all-namespaces"] if namespace == "--all-namespaces" else ["-n", namespace]
    return _run(["kubectl", "get", "statefulsets"] + ns_flag + ["-o", "wide"])


# ── Services & Networking ─────────────────────────────────────────────────────

def list_services(namespace: str = "--all-namespaces") -> str:
    ns_flag = ["--all-namespaces"] if namespace == "--all-namespaces" else ["-n", namespace]
    return _run(["kubectl", "get", "services"] + ns_flag + ["-o", "wide"])


def list_ingresses(namespace: str = "--all-namespaces") -> str:
    ns_flag = ["--all-namespaces"] if namespace == "--all-namespaces" else ["-n", namespace]
    return _run(["kubectl", "get", "ingresses"] + ns_flag)


# ── Events ────────────────────────────────────────────────────────────────────

def get_events(namespace: str = "--all-namespaces", warnings_only: bool = False) -> str:
    ns_flag = ["--all-namespaces"] if namespace == "--all-namespaces" else ["-n", namespace]
    cmd = ["kubectl", "get", "events"] + ns_flag + ["--sort-by=.lastTimestamp"]
    if warnings_only:
        cmd += ["--field-selector=type=Warning"]
    return _run(cmd)


# ── Problem detection ─────────────────────────────────────────────────────────

def _get_pods_json() -> list[dict]:
    raw = _run(["kubectl", "get", "pods", "--all-namespaces", "-o", "json"])
    try:
        return json.loads(raw).get("items", [])
    except json.JSONDecodeError:
        return []


def list_failed_pods() -> str:
    pods = _get_pods_json()
    lines = ["NAMESPACE\tNAME\tSTATUS\tREASON"]
    for pod in pods:
        ns = pod["metadata"]["namespace"]
        name = pod["metadata"]["name"]
        phase = pod["status"].get("phase", "")
        reason = ""
        for cs in pod["status"].get("containerStatuses", []):
            waiting = cs.get("state", {}).get("waiting", {})
            if waiting:
                reason = waiting.get("reason", "")
        if phase in ("Failed", "Unknown") or reason in (
            "CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull",
            "OOMKilled", "Error"
        ):
            lines.append(f"{ns}\t{name}\t{phase}\t{reason}")
    return "\n".join(lines) if len(lines) > 1 else "No failed pods found."


def list_pending_pods() -> str:
    pods = _get_pods_json()
    lines = ["NAMESPACE\tNAME\tREASON"]
    for pod in pods:
        if pod["status"].get("phase") == "Pending":
            ns = pod["metadata"]["namespace"]
            name = pod["metadata"]["name"]
            # Grab first condition message
            msg = ""
            for cond in pod["status"].get("conditions", []):
                if cond.get("status") == "False":
                    msg = cond.get("message", "")
                    break
            lines.append(f"{ns}\t{name}\t{msg}")
    return "\n".join(lines) if len(lines) > 1 else "No pending pods found."


def detect_crashloop() -> str:
    pods = _get_pods_json()
    lines = ["NAMESPACE\tNAME\tRESTARTS"]
    for pod in pods:
        ns = pod["metadata"]["namespace"]
        name = pod["metadata"]["name"]
        for cs in pod["status"].get("containerStatuses", []):
            reason = cs.get("state", {}).get("waiting", {}).get("reason", "")
            restarts = cs.get("restartCount", 0)
            if reason == "CrashLoopBackOff":
                lines.append(f"{ns}\t{name}\t{restarts}")
    return "\n".join(lines) if len(lines) > 1 else "No CrashLoopBackOff pods."


def detect_imagepull_errors() -> str:
    pods = _get_pods_json()
    lines = ["NAMESPACE\tNAME\tIMAGE\tREASON"]
    for pod in pods:
        ns = pod["metadata"]["namespace"]
        name = pod["metadata"]["name"]
        for cs in pod["status"].get("containerStatuses", []):
            reason = cs.get("state", {}).get("waiting", {}).get("reason", "")
            if reason in ("ImagePullBackOff", "ErrImagePull"):
                image = cs.get("image", "unknown")
                lines.append(f"{ns}\t{name}\t{image}\t{reason}")
    return "\n".join(lines) if len(lines) > 1 else "No image pull errors."


def detect_oomkilled() -> str:
    pods = _get_pods_json()
    lines = ["NAMESPACE\tNAME\tCONTAINER"]
    for pod in pods:
        ns = pod["metadata"]["namespace"]
        name = pod["metadata"]["name"]
        for cs in pod["status"].get("containerStatuses", []):
            last = cs.get("lastState", {}).get("terminated", {})
            if last.get("reason") == "OOMKilled":
                lines.append(f"{ns}\t{name}\t{cs['name']}")
    return "\n".join(lines) if len(lines) > 1 else "No OOMKilled containers."


# ── Storage ───────────────────────────────────────────────────────────────────

def list_pvcs(namespace: str = "--all-namespaces") -> str:
    ns_flag = ["--all-namespaces"] if namespace == "--all-namespaces" else ["-n", namespace]
    return _run(["kubectl", "get", "pvc"] + ns_flag)


# ── Cluster health summary ────────────────────────────────────────────────────

def cluster_health_summary() -> str:
    sections = {
        "Nodes": get_nodes(),
        "Failed/Problem Pods": list_failed_pods(),
        "Pending Pods": list_pending_pods(),
        "CrashLoopBackOff": detect_crashloop(),
        "ImagePull Errors": detect_imagepull_errors(),
        "OOMKilled": detect_oomkilled(),
        "Recent Warning Events": get_events(warnings_only=True),
    }
    parts = []
    for title, data in sections.items():
        parts.append(f"=== {title} ===\n{data}")
    return "\n\n".join(parts)
