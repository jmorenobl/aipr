import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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
def base_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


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
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    server = ThreadingHTTPServer(("127.0.0.1", 0), NotHttp)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        reply = UrllibDecisionClient().post(f"http://127.0.0.1:{server.server_address[1]}/", {})
    finally:
        server.shutdown()
        server.server_close()
    assert reply.status is None
