import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.config import FRONTEND_URL
from app.db import health_check
from app.routes.search import router as search_router
from app.routes.analytics import router as analytics_router
from app.routes.experiments import router as experiments_router
from app.routes.events import router as events_router

logger = logging.getLogger("stylesearch.api")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="StyleSearch AI API", version="0.4.0")

# Allow PATCH so the experiment dashboard can update status after preflight.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_observability(request: Request, call_next):
    """Attach a request ID and log the status and latency of each request."""
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except Exception:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        logger.exception(
            "request_id=%s method=%s path=%s latency_ms=%s status=500 (unhandled)",
            request_id, request.method, request.url.path, latency_ms,
        )
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR",
                                "message": "An unexpected error occurred.",
                                "request_id": request_id}},
            headers={"X-Request-ID": request_id},
        )
    latency_ms = round((time.perf_counter() - start) * 1000, 1)
    logger.info(
        "request_id=%s method=%s path=%s status=%s latency_ms=%s",
        request_id, request.method, request.url.path, response.status_code, latency_ms,
    )
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(ValidationError)
def validation_exception_handler(request: Request, exc: ValidationError):
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


@app.on_event("startup")
def preload_ai_search_artifacts():
    """Load embedding artifacts at startup to avoid a cold first search."""
    from app.services.semantic_retrieval_service import _load_artifacts, EmbeddingArtifactsUnavailable
    try:
        _load_artifacts()
    except EmbeddingArtifactsUnavailable:
        # Let keyword search start before the embedding model has been generated.
        pass


@app.get("/health")
def health():
    """Report API and database health."""
    db_status = health_check()
    return {"status": "ok" if db_status["connected"] else "degraded", "db": db_status}


app.include_router(search_router, prefix="", tags=["search"])
app.include_router(analytics_router)
app.include_router(experiments_router)
app.include_router(events_router)
