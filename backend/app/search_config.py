SEARCH_TYPE = "baseline"
SEARCH_VERSION = "baseline_v1"

SEARCH_VERSION_BY_MODE = {
    "baseline": "baseline_v1",
    "ai": "ai_v1",
    "hybrid": "hybrid_v1",
}

TS_RANK_WEIGHTS = [0.1, 0.2, 0.4, 1.0]

TRIGRAM_FALLBACK_THRESHOLD = 5
TRIGRAM_SIMILARITY_MIN = 0.6

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

VALID_SORT_OPTIONS = {"relevance", "price_asc", "price_desc", "rating", "popularity"}

VALID_RETRIEVAL_MODES = {"baseline", "ai", "hybrid"}
DEFAULT_RETRIEVAL_MODE = "baseline"

SEMANTIC_WEIGHT = 0.5
LEXICAL_WEIGHT = 0.5

SEMANTIC_CANDIDATE_LIMIT = 50
SEMANTIC_SIMILARITY_MIN = 0.2
LEXICAL_CANDIDATE_LIMIT = 50
