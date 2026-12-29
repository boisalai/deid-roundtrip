"""Connection to the local inference server. This project never talks to a remote AI.

oMLX runs only on a Mac; Ollama runs on Windows and Linux too. Ollama needs three precautions: it
also offers models that run on its own servers, it cuts a long text without a word, and it lets a
model think at length.
"""

import ipaddress
import os
from urllib.parse import urlsplit

from httpx2 import HTTPError
from openai import (
    APIError,
    AuthenticationError,
    DefaultAsyncHttpx2Client,
    DefaultHttpx2Client,
    OpenAI,
    PermissionDeniedError,
)
from pydantic_ai.exceptions import AgentRunError, ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelRequest, ModelResponse
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider

DEFAULT_URL = "http://127.0.0.1:8001/v1"
# A proxy set on this computer (HTTP_PROXY, or the network settings) would receive the whole text,
# even on its way to 127.0.0.1. A redirect would send it to another host.
STRAIGHT_TO_THE_SERVER = {"trust_env": False, "follow_redirects": False}
ROOM_FOR_THE_ANSWER = 4096  # tokens: the longest answer of the detector


class ServerError(Exception):
    """The local server cannot be used; the message never quotes a document."""


class TextTooLong(AgentRunError):
    """The server would have cut the text, and the names in the missing part would stay readable."""


class NotEnoughMemory(AgentRunError):
    """The server runs, but the model does not fit in the free memory."""


def lacks_memory(error: BaseException) -> bool:
    """oMLX answers 507. Ollama answers 500: "model requires more system memory (…)"."""
    if not isinstance(error, ModelHTTPError):
        return False
    return error.status_code == 507 or "more system memory" in str(error.body)


def is_loopback(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def server() -> dict[str, str]:
    """Address and key of the local server, from the environment; refuses any other host."""
    url = os.environ.get("LLM_BASE_URL", DEFAULT_URL)
    if not is_loopback(url):
        raise SystemExit(f"Refused: the detector must run on this machine, not on {url}.")
    return {"base_url": url, "api_key": os.environ.get("LLM_API_KEY", "unused")}


def ollama_models() -> dict[str, bool] | None:
    """The models of Ollama, and whether each one runs here. None: this is another server.

    A server that does not answer is an error, never "another server": the precautions would fall.
    """
    address = urlsplit(server()["base_url"])
    with DefaultHttpx2Client(**STRAIGHT_TO_THE_SERVER, timeout=5) as client:
        answer = client.get(f"{address.scheme}://{address.netloc}/api/tags")
    if answer.is_server_error:
        answer.raise_for_status()
    try:
        return {model["name"]: is_here(model) for model in answer.json()["models"]}
    except (ValueError, LookupError, TypeError):
        return None


def is_here(model: dict) -> bool:
    """Ollama passes the text of a "cloud" model on to its own servers."""
    return not model.get("remote_host") and not model["name"].endswith("cloud")


class LocalOllama(OllamaModel):
    """Asks first if the whole text fits: through the address that this project uses, Ollama would
    cut its beginning and say nothing."""

    async def request(self, messages: list[ModelMessage], *settings) -> ModelResponse:
        address = urlsplit(self.base_url)
        root = f"{address.scheme}://{address.netloc}/api"
        said = [{"role": role, "content": text} for m in messages for role, text in texts(m)]
        async with DefaultAsyncHttpx2Client(**STRAIGHT_TO_THE_SERVER, timeout=600) as client:
            question = {"model": self.model_name, "messages": said, "think": False}
            question |= {"stream": False, "truncate": False, "options": {"num_predict": 1}}
            try:
                read = (await client.post(f"{root}/chat", json=question)).json()
                running = (await client.get(f"{root}/ps")).json()["models"]
                room = next(m["context_length"] for m in running if m["name"] == self.model_name)
                whole = read["prompt_eval_count"] + ROOM_FOR_THE_ANSWER <= room
            except HTTPError:
                raise AgentRunError("the local server does not answer") from None
            except (ValueError, LookupError, TypeError, StopIteration):
                whole = False
        if not whole:
            raise TextTooLong("the text does not fit in the memory of the model")
        return await super().request(messages, *settings)


def texts(message: ModelMessage) -> list[tuple[str, str]]:
    if not isinstance(message, ModelRequest):
        return [("assistant", message.text or "")]
    parts = [("user", str(part.content)) for part in message.parts]
    return [("system", message.instructions), *parts] if message.instructions else parts


def build_model(name: str | None = None) -> OpenAIChatModel:
    """Client for one model of the local server, LLM_MODEL if none is given."""
    name = name or os.environ.get("LLM_MODEL")
    if not name:
        raise SystemExit('LLM_MODEL is not set: run with "uv run --env-file .env".')
    client = DefaultAsyncHttpx2Client(**STRAIGHT_TO_THE_SERVER)
    try:
        offered = ollama_models()
    except HTTPError:
        raise AgentRunError("the local server does not answer") from None
    if offered is not None:
        name = name if ":" in name else f"{name}:latest"
        if name not in offered:
            raise SystemExit(f"Nothing was read: {name} is not on this server.")
        if not offered[name]:
            raise SystemExit(f"Refused: the detector must run on this machine, not {name}.")
        return LocalOllama(
            name,
            provider=OllamaProvider(**server(), http_client=client),
            settings=OpenAIChatModelSettings(openai_reasoning_effort="none"),
        )
    return OpenAIChatModel(name, provider=OpenAIProvider(**server(), http_client=client))


def list_models() -> list[str]:
    """The models that the local server offers."""
    with DefaultHttpx2Client(**STRAIGHT_TO_THE_SERVER) as http_client:
        client = OpenAI(**server(), http_client=http_client, max_retries=0, timeout=5)
        try:
            elsewhere = {name for name, here in (ollama_models() or {}).items() if not here}
            return sorted({model.id for model in client.models.list()} - elsewhere)
        except (AuthenticationError, PermissionDeniedError):
            raise ServerError("the local server refuses the key") from None
        except (APIError, HTTPError):
            raise ServerError("the local server does not answer") from None
