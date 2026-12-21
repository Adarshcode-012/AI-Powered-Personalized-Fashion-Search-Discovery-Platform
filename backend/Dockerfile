FROM python:3.12-slim

WORKDIR /app

# Install libpq headers and a compiler for dependencies that need a source build.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app/ ./backend/app/
COPY backend/alembic/ ./backend/alembic/
COPY backend/alembic.ini backend/start-render.sh ./backend/
COPY scripts/seed_database.py scripts/generate_product_embeddings.py ./scripts/
COPY data/processed/products.csv data/processed/users.csv data/processed/orders.csv data/processed/reviews.csv ./data/processed/
COPY data/synthetic/events.csv ./data/synthetic/
COPY ml/query_understanding/prompts/ ./ml/query_understanding/prompts/
RUN mkdir -p /app/ml/retrieval/artifacts

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

WORKDIR /app/backend
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
