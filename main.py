"""
main.py — Lightweight HTTP server exposing the Kagent API.

Endpoints:
  GET  /healthz          — liveness/readiness probe
  POST /ask              — { "question": "..." } → Markdown answer
  GET  /health-report    — full cluster health summary via LLM
"""
from __future__ import annotations

import json
import logging
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from tools.agent import answer
from tools.k8s_tools import cluster_health_summary
from tools.ollama_client import ask

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # suppress default access log noise
        log.info(fmt, *args)

    def _send(self, status: int, body: str, content_type: str = "application/json"):
        encoded = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        if self.path == "/healthz":
            self._send(200, json.dumps({"status": "ok"}))
        elif self.path in ("/", "/index.html"):
            ui_path = os.path.join(os.path.dirname(__file__), "ui", "index.html")
            with open(ui_path, "rb") as f:
                html = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
        elif self.path == "/health-report":
            data = cluster_health_summary()
            prompt = (
                "You are a Kubernetes expert. Produce a concise daily health report "
                "in Markdown from the following cluster data:\n\n" + data
            )
            report = ask(prompt)
            self._send(200, json.dumps({"report": report}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path == "/ask":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            try:
                payload = json.loads(body)
                question = payload.get("question", "").strip()
                if not question:
                    self._send(400, json.dumps({"error": "question is required"}))
                    return
                log.info("Question: %s", question)
                response = answer(question)
                self._send(200, json.dumps({"answer": response}))
            except json.JSONDecodeError:
                self._send(400, json.dumps({"error": "invalid JSON"}))
        else:
            self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    log.info("Kagent starting on port %d", port)
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
