# Deployment Guide

## Prerequisites
- Docker + Docker Compose (v2)
- A `.env` file at the project root (copy from `.env.example`)

## Option A — Local / VPS with Docker Compose

```bash
cp .env.example .env
# edit .env: set JWT_SECRET, MODEL_API_KEY, MODEL_BASE_URL, MODEL_NAME

docker compose up -d --build
docker compose exec backend python seed_data.py
```

Services:
| Service  | URL                          |
|----------|------------------------------|
| Frontend | http://localhost:3000        |
| Backend  | http://localhost:8000        |
| API docs | http://localhost:8000/docs   |

## Option B — Single public entry point (nginx proxy)

Expose one port (80) that routes `/api` → backend and everything else → frontend:

```bash
# Build the frontend so the browser talks through the proxy on the same origin
NEXT_PUBLIC_API_URL=http://YOUR_HOST/api/v1 docker compose build frontend

docker compose --profile proxy up -d
```

Now everything is reachable at `http://YOUR_HOST` (and `/api/v1` for the API).

## Option C — Cloud (AWS/GCP/Azure)

The `docker compose` setup maps cleanly to any managed container service:

1. **Push images to a registry**
   ```bash
   docker tag mcpserver-backend $REGISTRY/mcp-backend
   docker tag mcpserver-frontend $REGISTRY/mcp-frontend
   docker push $REGISTRY/mcp-backend
   docker push $REGISTRY/mcp-frontend
   ```
2. **Provision managed services** (recommended for production):
   - PostgreSQL (RDS / Cloud SQL / Azure Database)
   - Redis (ElastiCache / Memorystore / Azure Cache)
   - Store `JWT_SECRET` and `MODEL_API_KEY` in the platform secret manager.
3. **Run containers** as a service (ECS / GKE / App Service) with:
   - Backend: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
   - Frontend: `node server.js` (Next.js standalone)
   - A load balancer / ingress in front; enable HTTPS.

> Note: `CHROMA_DIR` must point to a persistent volume so embeddings survive restarts.

## Environment variables (key ones)

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | PostgreSQL DSN |
| `REDIS_URL` | Redis DSN |
| `JWT_SECRET` | HMAC key for tokens (use a long random string) |
| `MODEL_API_KEY` | LLM provider key |
| `MODEL_BASE_URL` | OpenAI-compatible endpoint |
| `MODEL_NAME` | Model identifier |
| `CORS_ORIGINS` | Allowed frontend origins |
| `RANDOM_FLAG_RATE` | % of interactions flagged for QA (0–1) |
| `CONFIDENCE_THRESHOLD` | Low-confidence flag threshold |

## Operations
- **Seed data:** `docker compose exec backend python seed_data.py`
- **Logs:** `docker compose logs -f backend`
- **Backup:** the `pgdata` and `chroma` volumes hold all persisted state.
- **Scaling:** run multiple backend replicas behind the proxy (stateless API; state lives in Postgres/Redis/Chroma).