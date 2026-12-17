"""Shared Gemini call with structured (JSON-schema) output, timeouts, retries and a fallback model."""

import logging
import time
from functools import lru_cache
from typing import TypeVar

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from ..config import get_settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

RETRYABLE = {429, 500, 502, 503, 504}


class GeminiUnavailable(RuntimeError):
    pass


@lru_cache
def _client() -> genai.Client:
    s = get_settings()
    # Without a timeout an overloaded model can hang a request for minutes.
    return genai.Client(
        api_key=s.gemini_api_key,
        http_options=types.HttpOptions(timeout=s.gemini_timeout_seconds * 1000),
    )


def _call(model: str, contents: list, schema: type[T], attempts: int) -> T:
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0.1,
    )
    delay = 3.0
    for attempt in range(1, attempts + 1):
        try:
            response = _client().models.generate_content(model=model, contents=contents, config=config)
            if isinstance(response.parsed, schema):
                return response.parsed
            return schema.model_validate_json(response.text or "")
        except errors.APIError as exc:
            if exc.code not in RETRYABLE:
                raise
            reason = f"HTTP {exc.code}"
        except httpx.TimeoutException:
            reason = "timeout"
        if attempt == attempts:
            raise GeminiUnavailable(f"{model} unavailable ({reason}) after {attempts} attempts")
        log.warning("Gemini %s %s, retrying in %.0fs", model, reason, delay)
        time.sleep(delay)
        delay *= 2
    raise RuntimeError("unreachable")


def generate_structured(model: str, contents: list, schema: type[T]) -> T:
    """Try `model`; if it stays overloaded or times out, use the configured fallback model."""
    fallback = get_settings().gemini_fallback_model
    if not fallback or fallback == model:
        return _call(model, contents, schema, attempts=4)
    try:
        return _call(model, contents, schema, attempts=2)
    except GeminiUnavailable as exc:
        log.warning("%s — falling back to %s", exc, fallback)
        return _call(fallback, contents, schema, attempts=3)
