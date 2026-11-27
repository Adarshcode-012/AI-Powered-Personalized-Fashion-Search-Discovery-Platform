from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def health_check() -> dict:
    """Report database connectivity, PostgreSQL version, and pgvector status."""
    result = {
        "connected": False,
        "postgres_version": None,
        "pgvector_installed": False,
        "pgvector_version": None,
        "error": None,
    }
    try:
        with engine.connect() as conn:
            result["connected"] = True
            result["postgres_version"] = conn.execute(
                text("SHOW server_version")
            ).scalar()
            row = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ).fetchone()
            if row:
                result["pgvector_installed"] = True
                result["pgvector_version"] = row[0]
    except Exception as exc:  # noqa: BLE001 - surfaced to the caller, not swallowed
        result["error"] = str(exc)
    return result
