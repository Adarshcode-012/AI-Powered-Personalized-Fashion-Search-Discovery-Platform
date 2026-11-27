# StyleSearch AI

StyleSearch AI is a fashion discovery demo with keyword, semantic, and hybrid search. It uses demo personas and interaction history to personalize product ranking and typeahead. Users can browse product details, save a wishlist, and inspect search analytics and A/B experiments.

The frontend uses React and TypeScript. The FastAPI backend uses PostgreSQL full-text search and pgvector. Semantic search uses locally generated TF-IDF and SVD embeddings. A rule-based parser handles queries without an external API key.

## Project walkthrough

See how a shopper narrows the catalog to running sneakers and opens a product. Then follow a search team through conversion metrics, the search funnel, query performance, and an investigation into a search with no results.

![StyleSearch AI walkthrough showing the catalog, product search, a product detail page, and search analytics](docs/media/stylesearch-walkthrough.gif)

[Watch or download the 31-second MP4](docs/media/stylesearch-walkthrough.mp4?raw=true)

## Quick start

Use Docker Desktop in Linux container mode or Docker Engine with Compose. From the repository root, run the setup commands against a fresh database.

```bash
docker compose build
docker compose up -d --wait db
docker compose run --rm --no-deps backend python -m alembic upgrade head
docker compose run --rm --no-deps backend python /app/scripts/seed_database.py
docker compose run --rm --no-deps backend python /app/scripts/generate_product_embeddings.py
docker compose up -d
```

Open [the frontend](http://localhost:5173) or [the API reference](http://localhost:8000/docs). Try `black shirt under 2000`, switch between Keyword, AI, and Hybrid, or select a demo persona to try the wishlist and profile. Use the interactive API reference to create an experiment before opening its results in the dashboard.

Compose stores database data and generated embedding artifacts in named volumes. Reseeding preserves existing embeddings. After changing the catalog, regenerate embeddings and restart the backend so it loads the updated model.

## Development and tests

Use Python 3.12, Node.js 24, and PostgreSQL 16 with pgvector. For host development, start the database with `docker compose up -d --wait db` or set `DATABASE_URL` for a local PostgreSQL instance. Use a development instance with permission to create test databases. Copy `.env.example` to `.env` if you need local configuration.

```bash
python -m pip install -r backend/requirements.txt
cd backend
python -m alembic upgrade head
cd ..
python scripts/seed_database.py
python scripts/generate_product_embeddings.py
python scripts/validate_data.py
python scripts/validate_analytics_data.py
python -m pytest tests/
```

Start the backend with `python -m uvicorn app.main:app --app-dir backend --reload`. Start the frontend from its own terminal.

```bash
cd frontend
npm ci
npm run lint
npm test
npm run build
npm run dev
```

The GitHub Actions workflow runs the backend suite with PostgreSQL and pgvector, and checks the frontend on Node.js 24.

## Demo data

The repository includes seed CSVs for 597 synthetic products, 65 synthetic users, and simulated events, orders, and reviews. The catalog uses illustrative images selected by product subtype and tinted to match the catalog color. Search analytics and experiment outcomes are for demonstration.

To rebuild the CSVs, run the scripts in this order from the repository root.

```bash
python scripts/generate_raw_products.py
python scripts/process_products.py
python scripts/generate_users.py
python scripts/generate_synthetic_events.py
python scripts/generate_orders_reviews.py
```

## License

[MIT](LICENSE)
