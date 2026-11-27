import json
from pathlib import Path
from typing import List, Tuple, Optional

import joblib
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product, EMBEDDING_DIM
from app.repositories.product_repository import _apply_filters
from app.search_config import SEMANTIC_SIMILARITY_MIN

ROOT = Path(__file__).resolve().parent.parent.parent.parent
ARTIFACTS_DIR = ROOT / "ml" / "retrieval" / "artifacts"
VECTORIZER_PATH = ARTIFACTS_DIR / "tfidf_vectorizer.joblib"
SVD_PATH = ARTIFACTS_DIR / "svd_model.joblib"
METADATA_PATH = ARTIFACTS_DIR / "embedding_metadata.json"

_vectorizer = None
_svd = None
_metadata = None


class EmbeddingArtifactsUnavailable(Exception):
    """Raised when the local embedding model has not been generated."""


def _load_artifacts():
    global _vectorizer, _svd, _metadata
    if _vectorizer is None:
        if not VECTORIZER_PATH.exists() or not SVD_PATH.exists():
            raise EmbeddingArtifactsUnavailable(
                "Embedding artifacts not found — run "
                "scripts/generate_product_embeddings.py first."
            )
        _vectorizer = joblib.load(VECTORIZER_PATH)
        _svd = joblib.load(SVD_PATH)
        _metadata = json.loads(METADATA_PATH.read_text())
    return _vectorizer, _svd, _metadata


def embed_query(normalized_query: str) -> Optional[List[float]]:
    """Transform a query with the catalog model and return None without vocabulary overlap."""
    vectorizer, svd, metadata = _load_artifacts()
    tfidf_vec = vectorizer.transform([normalized_query])

    if tfidf_vec.nnz == 0:
        return None

    reduced = svd.transform(tfidf_vec)[0]

    dim = metadata["dimension"]
    if len(reduced) < dim:
        reduced = np.pad(reduced, (0, dim - len(reduced)))

    norm = np.linalg.norm(reduced)
    if norm == 0:
        return None
    reduced = reduced / norm
    return reduced.tolist()


def semantic_search(
    session: Session, normalized_query: str, limit: int = 50, filters=None,
) -> List[Tuple[str, float]]:
    """Return product IDs and cosine similarity scores in descending order."""
    try:
        query_vector = embed_query(normalized_query)
    except EmbeddingArtifactsUnavailable:
        return []

    if query_vector is None:
        return []

    distance_expr = Product.embedding.cosine_distance(query_vector)
    stmt = (
        select(Product.product_id, distance_expr.label("distance"))
        .where(Product.embedding.isnot(None), distance_expr <= 1 - SEMANTIC_SIMILARITY_MIN)
        .order_by(distance_expr.asc())
        .limit(limit)
    )
    if filters is not None:
        stmt = _apply_filters(stmt, filters)
    rows = session.execute(stmt).all()
    return [(pid, 1.0 - float(dist)) for pid, dist in rows]
