#!/bin/sh
set -eu
cd /app/backend
: "${DATABASE_URL:?Missing database connection}"
python -m alembic upgrade head
python /app/scripts/seed_database.py
python /app/scripts/generate_product_embeddings.py
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}"
