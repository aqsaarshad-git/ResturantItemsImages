"""Shared Gemini call with structured (JSON-schema) output and retries."""

import logging
import time
from functools import lru_cache
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from ..config import get_settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

RETRYABLE = {429, 500, 502, 503, 504}


@lru_cache
def _client() -> genai.Client:
    return genai.Client(api_key=get_settings().gemini_api_key)


def generate_structured(model: str, contents: list, schema: type[T], attempts: int = 4) -> T:
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0.1,
    )
    delay = 2.0
    for attempt in range(1, attempts + 1):
        try:
            response = _client().models.generate_content(model=model, contents=contents, config=config)
            if isinstance(response.parsed, schema):
                return response.parsed
            return schema.model_validate_json(response.text or "")
        except errors.APIError as exc:
            if exc.code not in RETRYABLE or attempt == attempts:
                raise
            log.warning("Gemini %s returned %s, retrying in %.0fs", model, exc.code, delay)
        time.sleep(delay)
        delay *= 2
    raise RuntimeError("unreachable")
