"""The detector only ever talks to this machine. Offline: a small server on this machine answers."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from pydantic_ai.exceptions import AgentRunError

from deid_roundtrip.llm_detector import create_masking_agent, detect_with_llm
from deid_roundtrip.local_model import ServerError, build_model, is_loopback, list_models
from deid_roundtrip.window import sentence as told


@pytest.fixture
def serve():
    """Starts servers that answer always the same, and keep what they received."""
    started = []

    def start(status: int, body: str = "{}", location: str = "") -> tuple[str, list[bytes]]:
        received: list[bytes] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received.append(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                if location:
                    self.send_header("Location", location)
                self.end_headers()
                self.wfile.write(body.encode())

            do_POST = do_GET

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        started.append(server)
        return f"http://127.0.0.1:{server.server_port}", received

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


@pytest.fixture
def server_at(monkeypatch):
    def use(address: str) -> None:
        monkeypatch.setenv("LLM_MODEL", "any-model")
        monkeypatch.setenv("LLM_BASE_URL", f"{address}/v1")

    return use


def test_only_this_machine_is_local():
    for url in ("http://127.0.0.1:8001/v1", "http://localhost:11434/v1", "http://[::1]:8001/v1"):
        assert is_loopback(url)
    for url in ("https://api.anthropic.com", "http://192.168.1.10:8001/v1", "http://0.0.0.0/v1",
                "http://127.0.0.1.example.com/v1", ""):  # fmt: skip
        assert not is_loopback(url)


def test_a_remote_server_is_refused(server_at):
    server_at("https://api.example.com")
    for action in (build_model, list_models):
        with pytest.raises(SystemExit, match="Refused"):
            action()


@pytest.mark.parametrize("name", ["HTTP_PROXY", "http_proxy", "ALL_PROXY"])
def test_a_proxy_never_sees_the_text(serve, server_at, monkeypatch, name):
    """Without care, the whole text would go to the proxy on its way to 127.0.0.1."""
    address, received = serve(400)
    proxy, seen = serve(400)
    server_at(address)
    monkeypatch.setenv(name, proxy)
    with pytest.raises(Exception, match="400"):
        detect_with_llm("DOCUMENT FICTIF. Zoé Tanguay.", create_masking_agent(build_model()))
    with pytest.raises(ServerError):
        list_models()
    assert len(received) == 2 and b"Tanguay" in received[0] and not seen


def test_a_redirect_is_not_followed(serve, server_at):
    elsewhere, seen = serve(200)
    address, _ = serve(307, location=f"{elsewhere}/v1/chat/completions")
    server_at(address)
    with pytest.raises(Exception, match="307"):
        detect_with_llm("DOCUMENT FICTIF. Zoé Tanguay.", create_masking_agent(build_model()))
    with pytest.raises(ServerError):
        list_models()
    assert not seen


def test_the_models_of_the_server(serve, server_at):
    server_at(serve(200, '{"object": "list", "data": [{"id": "b"}, {"id": "a"}]}')[0])
    assert list_models() == ["a", "b"]
    server_at(serve(401)[0])
    with pytest.raises(ServerError, match="refuses the key"):
        list_models()
    server_at("http://127.0.0.1:9")
    with pytest.raises(ServerError, match="does not answer"):
        list_models()


@pytest.mark.parametrize(
    ("status", "said"), [(404, "Choisissez-en un autre"), (401, "--env-file .env"), (400, "oMLX")]
)
def test_an_error_of_the_model_never_quotes_the_document(serve, server_at, status, said):
    server_at(serve(status, '{"error": {"message": "Zoé Tanguay"}}')[0])
    with pytest.raises(AgentRunError) as error:
        detect_with_llm("DOCUMENT FICTIF. Zoé Tanguay.", create_masking_agent(build_model()))
    sentence = told(error.value)
    assert said in sentence and "Tanguay" not in sentence
