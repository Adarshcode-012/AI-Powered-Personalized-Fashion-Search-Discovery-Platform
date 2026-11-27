from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_session
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/search")
def get_search_analytics(
    date_from: Optional[date] = Query(default=None, description="ISO date (YYYY-MM-DD), inclusive"),
    date_to: Optional[date] = Query(default=None, description="ISO date (YYYY-MM-DD), inclusive"),
    search_mode: Optional[str] = Query(default=None, description="baseline | ai | hybrid"),
    session: Session = Depends(get_session),
):
    """Return search metrics and the conversion funnel in one request."""
    return {
        "kpis": analytics_service.kpi_summary(session, date_from, date_to, search_mode),
        "funnel": analytics_service.search_funnel(session, date_from, date_to),
    }


@router.get("/queries")
def get_query_analytics(
    limit: int = Query(default=30, ge=1, le=200),
    min_sessions: int = Query(default=1, ge=1),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    session: Session = Depends(get_session),
):
    return {"rows": analytics_service.query_performance(
        session, limit, min_sessions, date_from, date_to)}


@router.get("/zero-results")
def get_zero_result_analytics(
    limit: int = Query(default=30, ge=1, le=200),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    session: Session = Depends(get_session),
):
    return {"rows": analytics_service.zero_result_queries(session, limit, date_from, date_to)}


@router.get("/reformulation")
def get_reformulation_analytics(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    session: Session = Depends(get_session),
):
    return analytics_service.reformulation_analysis(session, date_from, date_to)


@router.get("/products")
def get_product_analytics(
    limit: int = Query(default=20, ge=1, le=200),
    min_impressions: int = Query(default=3, ge=1),
    category: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    session: Session = Depends(get_session),
):
    return {"rows": analytics_service.product_performance(
        session, limit, min_impressions, category, date_from, date_to)}


@router.get("/root-cause")
def get_root_cause_analysis(
    query: str = Query(..., min_length=1, description="Exact search query text to investigate"),
    session: Session = Depends(get_session),
):
    """Return the observed search signals associated with a query."""
    return analytics_service.root_cause_report(session, query)
