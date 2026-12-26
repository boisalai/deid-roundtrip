"""The detector only ever talks to this machine. Offline: a small server on this machine answers."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from pydantic_ai.exceptions import AgentRunError

from deid_roundtrip.llm_detector import create_masking_agent, detect_with_llm
from deid_roundtrip.local_model import (
    ServerError,
    TextTooLong,
    build_model,
    is_loopback,
    list_models,
)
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
    # The others only ask which server this is, and which models it has.
    assert [b"Tanguay" in body for body in received if body] == [True] and not seen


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


# --- Ollama -------------------------------------------------------------------------------


@pytest.fixture
def ollama(server_at):
    """What Ollama answers: `long` texts are refused where it can, cut elsewhere."""
    servers = []

    def start(tokens: int = 1000, room: int = 32768) -> list[tuple[str, dict]]:
        seen = []
        models = [
            {"name": "good:latest"},
            {"name": "far:20b", "remote_host": "https://ollama.com:443"},
            {"name": "gpt-oss:120b-cloud"},
        ]
        found = {"renseignements": [{"categorie": "PERSONNE", "texte": "Zoé Tanguay"}]}
        message = {"role": "assistant", "content": json.dumps(found)}
        answers = {
            "/api/tags": {"models": models},
            "/api/ps": {"models": [{"name": "good:latest", "context_length": room}]},
            "/api/chat": {"prompt_eval_count": tokens},
            "/v1/models": {"object": "list", "data": [{"id": m["name"]} for m in models]},
            "/v1/chat/completions": {
                "id": "1", "object": "chat.completion", "created": 0, "model": "good:latest",
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
            },
        }  # fmt: skip

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("content-length", 0)))
                seen.append((self.path, json.loads(body or "{}")))
                cut = self.path == "/api/chat" and tokens > room
                content = json.dumps({"error": "too long"} if cut else answers[self.path]).encode()
                self.send_response(400 if cut else 200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            do_GET = do_POST

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        server_at(f"http://127.0.0.1:{server.server_port}")
        return seen

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


TEXT = "DOCUMENT FICTIF. Zoé Tanguay."


def test_ollama_reads_the_whole_text_without_thinking(ollama):
    seen = ollama()
    found = detect_with_llm(TEXT, create_masking_agent(build_model("good")))
    assert [TEXT[e.start : e.end] for e in found.entities] == ["Zoé Tanguay"]
    first, second = (body for path, body in seen if path.endswith(("/chat", "/completions")))
    assert first["truncate"] is False and second["reasoning_effort"] == "none"
    assert second["response_format"]["type"] == "json_schema"
    said = [[(m["role"], m["content"]) for m in body["messages"]] for body in (first, second)]
    assert said[0] == said[1] and [role for role, _ in said[0]] == ["system", "user"]


@pytest.mark.parametrize(("tokens", "room"), [(9000, 4096), (30000, 32768)])
def test_a_text_that_ollama_would_cut_is_refused(ollama, tokens, room):
    seen = ollama(tokens, room)  # the second one leaves no room for the answer
    with pytest.raises(TextTooLong) as error:
        detect_with_llm(TEXT, create_masking_agent(build_model("good")))
    assert "/v1/chat/completions" not in [path for path, _ in seen]
    assert "trop long" in told(error.value)


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("far:20b", "sur cet ordinateur"),
        ("gpt-oss:120b-cloud", "sur cet ordinateur"),
        ("unknown", "Choisissez-en un autre"),
    ],
)
def test_a_model_of_ollama_that_runs_elsewhere_never_sees_the_text(ollama, name, said):
    seen = ollama()
    with pytest.raises(SystemExit) as error:
        build_model(name)
    assert said in told(error.value) and [path for path, _ in seen] == ["/api/tags"]
    assert list_models() == ["good:latest"]


def test_a_server_that_does_not_answer_is_not_taken_for_another(serve, server_at):
    """Ollama, when it is slow, would lose its precautions."""
    for address in ("http://127.0.0.1:9", serve(503)[0]):
        server_at(address)
        with pytest.raises(AgentRunError, match="does not answer"):
            build_model("good")
