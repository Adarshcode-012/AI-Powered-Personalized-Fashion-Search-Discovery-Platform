import json
import time
from pathlib import Path

import requests

from app.config import ANTHROPIC_API_KEY
from app.schemas.query_intent import QueryIntent, QueryUnderstandingResult
from app.services.query_normalization import normalize_query

PROMPT_VERSION = "query_parser_v1"
MODEL = "claude-haiku-4-5-20251001"
API_URL = "https://api.anthropic.com/v1/messages"
TIMEOUT_SECONDS = 8
MAX_RETRIES = 2

_PROMPT_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "ml" / "query_understanding" / "prompts" / f"{PROMPT_VERSION}.txt"
)


class LLMParserUnavailable(Exception):
    """Tell the caller to try the fallback parser."""


def _load_prompt_template() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def parse_query_llm(raw_query: str) -> QueryUnderstandingResult:
    if not ANTHROPIC_API_KEY:
        raise LLMParserUnavailable(
            "ANTHROPIC_API_KEY is not configured — LLM parser unavailable, "
            "caller must use the fallback parser."
        )

    normalized = normalize_query(raw_query)
    prompt = _load_prompt_template().replace("{query}", raw_query)

    start = time.perf_counter()
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.post(
                API_URL,
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": MODEL,
                    "max_tokens": 300,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json()
            break
        except requests.RequestException as exc:
            last_error = exc
            continue
    else:
        raise LLMParserUnavailable(
            f"LLM API call failed after {MAX_RETRIES} attempts: {last_error}"
        )

    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    text_blocks = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
    raw_text = "".join(text_blocks).strip()

    try:
        parsed_json = json.loads(raw_text)
        intent = QueryIntent(**parsed_json)
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        raise LLMParserUnavailable(
            f"LLM output failed JSON/schema validation: {exc}. Raw output: {raw_text[:200]}"
        )

    usage = data.get("usage", {})

    return QueryUnderstandingResult(
        raw_query=raw_query, normalized_query=normalized, intent=intent,
        parser_type="llm", parser_version=PROMPT_VERSION, confidence=0.85,
        warnings=[], model=MODEL, prompt_version=PROMPT_VERSION,
        latency_ms=latency_ms,
        input_tokens=usage.get("input_tokens"),
        output_tokens=usage.get("output_tokens"),
        parse_success=True,
    )
