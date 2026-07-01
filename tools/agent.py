"""
agent.py — Intent router + prompt builder + response formatter.
"""
from __future__ import annotations

import re
from tools.k8s_tools import (
    cluster_health_summary, list_namespaces, list_pods, describe_pod,
    get_pod_logs, get_pod_logs_previous, get_pod_metrics, get_nodes,
    get_node_metrics, list_deployments, describe_deployment,
    list_services, list_ingresses, get_events, list_failed_pods,
    list_pending_pods, detect_crashloop, detect_imagepull_errors,
    detect_oomkilled, list_pvcs,
)
from tools.ollama_client import ask

SYSTEM_PROMPT = """You are a Kubernetes expert AI assistant.
Analyze the provided cluster data and answer the user's question.
Always respond in Markdown with these sections:
## Problem Summary
## Evidence
## Root Cause
## Recommended Fix
## Confidence
Keep answers concise and actionable."""


def _collect_context(question: str) -> str:
    """Decide which tools to call based on keywords in the question."""
    q = question.lower()
    parts: list[str] = []

    def add(label: str, data: str):
        parts.append(f"### {label}\n{data}")

    # Always include a lightweight overview
    add("Nodes", get_nodes())

    if any(w in q for w in ["health", "summary", "report", "overview", "unhealthy"]):
        add("Cluster Health", cluster_health_summary())
        return "\n\n".join(parts)

    if any(w in q for w in ["namespace"]):
        add("Namespaces", list_namespaces())

    if any(w in q for w in ["crash", "crashloop", "restart"]):
        add("CrashLoopBackOff Pods", detect_crashloop())
        # Try to get logs for crashing pods
        add("All Pod Status", list_pods())

    if any(w in q for w in ["image", "imagepull", "pull"]):
        add("ImagePull Errors", detect_imagepull_errors())

    if any(w in q for w in ["pending", "schedule", "scheduling"]):
        add("Pending Pods", list_pending_pods())

    if any(w in q for w in ["oom", "memory", "killed"]):
        add("OOMKilled", detect_oomkilled())
        add("Pod Metrics", get_pod_metrics())

    if any(w in q for w in ["cpu", "resource", "usage", "consuming", "top"]):
        add("Node Metrics", get_node_metrics())
        add("Pod Metrics", get_pod_metrics())

    if any(w in q for w in ["fail", "failed", "error", "broken"]):
        add("Failed Pods", list_failed_pods())
        add("Warning Events", get_events(warnings_only=True))

    if any(w in q for w in ["event"]):
        add("Events", get_events())

    if any(w in q for w in ["deploy", "deployment", "unavailable"]):
        add("Deployments", list_deployments())

    if any(w in q for w in ["service", "svc", "endpoint"]):
        add("Services", list_services())

    if any(w in q for w in ["log"]):
        add("All Pods", list_pods())

    # Extract pod name from question (heuristic: word before/after "pod")
    pod_match = re.search(r"\b([\w-]+-[\w-]+)\b", question)
    if pod_match and any(w in q for w in ["pod", "log", "restart", "crash"]):
        pod_name = pod_match.group(1)
        ns = "default"
        add(f"Pod Description ({pod_name})", describe_pod(pod_name, ns))
        add(f"Pod Logs ({pod_name})", get_pod_logs(pod_name, ns))
        add(f"Previous Logs ({pod_name})", get_pod_logs_previous(pod_name, ns))

    # Fallback: general pod list
    if not parts[1:]:  # only nodes were added
        add("All Pods", list_pods())
        add("Warning Events", get_events(warnings_only=True))

    return "\n\n".join(parts)


def answer(question: str) -> str:
    context = _collect_context(question)
    prompt = f"""{SYSTEM_PROMPT}

## Cluster Data
{context}

## User Question
{question}
"""
    return ask(prompt)
