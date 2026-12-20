# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Logging proxy in front of d3 (Ollama), shared by the AIP and aipr arms.

Listens on 127.0.0.1:11501, forwards POST /v1/systemone to Ollama and appends one JSON line per call
to the log. It adapts the reference runtime's request (model `jev-latest`, `state` wrapped twice) so
that d3 receives the same thing from both runtimes; aipr's request passes unchanged apart from the
model name. The run a call belongs to is read from the file named by --tag-file at call time.

Usage: python -I proxy.py --log calls.jsonl --tag-file current_run.txt
"""

import argparse
import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UPSTREAM = "http://localhost:11434/v1/systemone"
MODEL = "nemotron-decision-b4k"
LOCK = threading.Lock()


def normalize(body: dict) -> dict:
    state = body.get("state")
    if isinstance(state, dict) and set(state) == {"state"} and isinstance(state["state"], dict):
        state = state["state"]
    return {**body, "model": MODEL, "state": state}


def make_handler(log: Path, tag_file: Path) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            started = time.time()
            body = json.loads(raw)
            sent = normalize(body)
            request = urllib.request.Request(
                UPSTREAM,
                data=json.dumps(sent).encode(),
                headers={"Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    status, reply = response.status, response.read()
            except urllib.error.HTTPError as error:
                status, reply = error.code, error.read()
            tag = tag_file.read_text().strip() if tag_file.exists() else ""
            with LOCK, log.open("a") as out:
                out.write(
                    json.dumps(
                        {
                            "tag": tag,
                            "at": started,
                            "seconds": round(time.time() - started, 3),
                            "path": self.path,
                            "received": body,
                            "sent": sent,
                            "status": status,
                            "reply": json.loads(reply or b"null"),
                        }
                    )
                    + "\n"
                )
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args: object) -> None:
            pass

    return Handler


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--tag-file", type=Path, required=True)
    parser.add_argument("--port", type=int, default=11501)
    parser.add_argument(
        "--model", default="nemotron-decision-b4k", help="decision model every request is sent to"
    )
    args = parser.parse_args()
    MODEL = args.model
    ThreadingHTTPServer(
        ("127.0.0.1", args.port), make_handler(args.log, args.tag_file)
    ).serve_forever()
