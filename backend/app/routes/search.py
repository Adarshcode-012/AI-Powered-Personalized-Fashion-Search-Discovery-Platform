from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db import get_session
from app.schemas.search import SearchRequest, SearchResponse, ProductDetail
from app.services.search_service import run_search, get_product_detail
from app.services.typeahead_service import get_suggestions

router = APIRouter()


@router.post("/search", response_model=SearchResponse)
def search(request: SearchRequest, session: Session = Depends(get_session)):
    return run_search(session, request)


@router.get("/products/{product_id}", response_model=ProductDetail)
def get_product(product_id: str, session: Session = Depends(get_session)):
    product = get_product_detail(session, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.get("/suggestions")
def suggestions(
    q: str, user_id: str | None = None, session_id: str | None = None,
    experiment_id: str | None = None,
    session: Session = Depends(get_session),
):
    """Return personalized suggestions using local catalog and session data."""
    return get_suggestions(session, q, user_id=user_id, session_id=session_id,
                            experiment_id=experiment_id)
