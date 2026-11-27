import logging

from sqlalchemy.orm import Session

from app.schemas.query_intent import QueryUnderstandingResult
from app.services.llm_parser import parse_query_llm, LLMParserUnavailable
from app.services.fallback_parser import parse_query_fallback

logger = logging.getLogger("stylesearch.query_understanding")


def understand_query(session: Session, raw_query: str) -> QueryUnderstandingResult:
    if not raw_query or not raw_query.strip():
        return parse_query_fallback(session, raw_query)

    try:
        result = parse_query_llm(raw_query)
        logger.info(
            "query_understanding parser=llm success=True latency_ms=%s",
            result.latency_ms,
        )
        return result
    except LLMParserUnavailable as exc:
        logger.warning(
            "query_understanding parser=llm success=False reason=%s -> "
            "falling back to deterministic parser", str(exc),
        )
        result = parse_query_fallback(session, raw_query)
        result.warnings.append(f"LLM parser unavailable: {exc}")
        return result
