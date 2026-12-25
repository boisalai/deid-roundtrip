"""Connection to the local inference server. This project never talks to a remote AI."""

import ipaddress
import os
from urllib.parse import urlsplit

from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

DEFAULT_URL = "http://127.0.0.1:8001/v1"


def is_loopback(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def build_model() -> OpenAIChatModel:
    """Client for the local server named by the environment variables; refuses any other host."""
    name = os.environ.get("LLM_MODEL")
    if not name:
        raise SystemExit('LLM_MODEL is not set: run with "uv run --env-file .env".')
    url = os.environ.get("LLM_BASE_URL", DEFAULT_URL)
    if not is_loopback(url):
        raise SystemExit(f"Refused: the detector must run on this machine, not on {url}.")
    return OpenAIChatModel(
        name,
        provider=OpenAIProvider(base_url=url, api_key=os.environ.get("LLM_API_KEY", "unused")),
    )
