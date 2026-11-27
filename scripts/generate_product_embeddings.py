"""Fit the catalog embedding model and write product vectors to PostgreSQL."""
import sys
import json
from pathlib import Path

import numpy as np
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import select  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models.product import Product, EMBEDDING_DIM  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT / "ml" / "retrieval" / "artifacts"
VECTORIZER_PATH = ARTIFACTS_DIR / "tfidf_vectorizer.joblib"
SVD_PATH = ARTIFACTS_DIR / "svd_model.joblib"
METADATA_PATH = ARTIFACTS_DIR / "embedding_metadata.json"

EMBEDDING_MODEL_VERSION = "tfidf_svd_v1"
RANDOM_STATE = 42


def build_embedding_text(product: Product) -> str:
    """Repeat the title to give it more weight in the product embedding."""
    parts = [
        product.title, product.title, product.title,
        product.brand or "", product.category or "", product.subcategory or "",
        product.color or "", product.fit or "", product.material or "",
        product.occasion or "", product.style or "", product.gender or "",
    ]
    return " ".join(p for p in parts if p)


def main():
    session = SessionLocal()
    products = session.execute(
        select(Product).order_by(Product.product_id)
    ).scalars().all()

    if not products:
        raise SystemExit("No products found — seed the database first.")

    corpus = [build_embedding_text(p) for p in products]
    product_ids = [p.product_id for p in products]

    vectorizer = TfidfVectorizer(
        max_features=5000, stop_words="english", ngram_range=(1, 2),
    )
    tfidf_matrix = vectorizer.fit_transform(corpus)

    n_components = min(EMBEDDING_DIM, tfidf_matrix.shape[1] - 1, tfidf_matrix.shape[0] - 1)
    svd = TruncatedSVD(n_components=n_components, random_state=RANDOM_STATE)
    reduced = svd.fit_transform(tfidf_matrix)

    if reduced.shape[1] < EMBEDDING_DIM:
        pad = np.zeros((reduced.shape[0], EMBEDDING_DIM - reduced.shape[1]))
        reduced = np.hstack([reduced, pad])

    norms = np.linalg.norm(reduced, axis=1, keepdims=True)
    norms[norms == 0] = 1
    reduced = reduced / norms

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(vectorizer, VECTORIZER_PATH)
    joblib.dump(svd, SVD_PATH)
    metadata = {
        "embedding_model_version": EMBEDDING_MODEL_VERSION,
        "dimension": EMBEDDING_DIM,
        "svd_components": n_components,
        "random_state": RANDOM_STATE,
        "n_products_fitted_on": len(products),
        "explained_variance_ratio_sum": round(float(svd.explained_variance_ratio_.sum()), 4),
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2))

    BATCH_SIZE = 200
    for i in range(0, len(product_ids), BATCH_SIZE):
        batch_ids = product_ids[i:i + BATCH_SIZE]
        batch_vectors = reduced[i:i + BATCH_SIZE]
        for pid, vec in zip(batch_ids, batch_vectors):
            session.query(Product).filter(Product.product_id == pid).update(
                {"embedding": vec.tolist()}
            )
        session.commit()

    session.close()

    print(f"Generated embeddings for {len(product_ids)} products.")
    print(f"Model version: {EMBEDDING_MODEL_VERSION}, dimension: {EMBEDDING_DIM}, "
          f"actual SVD components: {n_components}")
    print(f"Explained variance ratio (sum): {metadata['explained_variance_ratio_sum']}")
    print(f"Artifacts written to {ARTIFACTS_DIR}")


if __name__ == "__main__":
    main()
