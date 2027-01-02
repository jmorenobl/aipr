import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler
from socketserver import ThreadingTCPServer

import pytest

from aipr.adapters.http import UrllibDecisionClient


class Echo(BaseHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        return

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200 if self.path == "/ok" else 404)
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def serve(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Callable[[type[BaseHTTPRequestHandler]], str]]:
    """Start a test server on 127.0.0.1 with the given handler and return its base URL."""
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    servers: list[ThreadingTCPServer] = []

    def start(handler: type[BaseHTTPRequestHandler]) -> str:
        # Not an HTTPServer: that one asks the network for its own name, which can hang on macOS.
        server = ThreadingTCPServer(("127.0.0.1", 0), handler)
        servers.append(server)
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()
        return f"http://127.0.0.1:{server.server_address[1]}"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def base_url(serve: Callable[[type[BaseHTTPRequestHandler]], str]) -> str:
    return serve(Echo)


def test_post_returns_status_and_body(base_url: str) -> None:
    reply = UrllibDecisionClient().post(f"{base_url}/ok", {"a": 1})
    assert (reply.status, reply.text) == (200, '{"a": 1}')


def test_post_returns_error_status_and_body(base_url: str) -> None:
    assert UrllibDecisionClient().post(f"{base_url}/other", {}).status == 404


def test_post_to_a_bad_url_reports_no_status() -> None:
    assert UrllibDecisionClient().post("not a url", {}).status is None


class NotHttp(BaseHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        return

    def do_POST(self) -> None:
        self.wfile.write(b"garbage that is no status line\r\n\r\n")


def test_post_to_a_server_that_does_not_speak_http_reports_no_status(
    serve: Callable[[type[BaseHTTPRequestHandler]], str],
) -> None:
    assert UrllibDecisionClient().post(f"{serve(NotHttp)}/", {}).status is None
