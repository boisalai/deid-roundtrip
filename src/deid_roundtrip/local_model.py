"""Connection to the local inference server. This project never talks to a remote AI."""

import ipaddress
import os
from urllib.parse import urlsplit

from openai import (
    APIError,
    AuthenticationError,
    DefaultAsyncHttpx2Client,
    DefaultHttpx2Client,
    OpenAI,
    PermissionDeniedError,
)
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

DEFAULT_URL = "http://127.0.0.1:8001/v1"
# A proxy set on this Mac (HTTP_PROXY, or the network settings) would receive the whole text, even
# on its way to 127.0.0.1. A redirect would send it to another host.
STRAIGHT_TO_THE_SERVER = {"trust_env": False, "follow_redirects": False}


class ServerError(Exception):
    """The local server cannot be used; the message never quotes a document."""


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


def build_model(name: str | None = None) -> OpenAIChatModel:
    """Client for one model of the local server, LLM_MODEL if none is given."""
    name = name or os.environ.get("LLM_MODEL")
    if not name:
        raise SystemExit('LLM_MODEL is not set: run with "uv run --env-file .env".')
    client = DefaultAsyncHttpx2Client(**STRAIGHT_TO_THE_SERVER)
    return OpenAIChatModel(name, provider=OpenAIProvider(**server(), http_client=client))


def list_models() -> list[str]:
    """The models that the local server offers."""
    with DefaultHttpx2Client(**STRAIGHT_TO_THE_SERVER) as http_client:
        client = OpenAI(**server(), http_client=http_client, max_retries=0, timeout=5)
        try:
            return sorted(model.id for model in client.models.list())
        except (AuthenticationError, PermissionDeniedError):
            raise ServerError("the local server refuses the key") from None
        except APIError:
            raise ServerError("the local server does not answer") from None
