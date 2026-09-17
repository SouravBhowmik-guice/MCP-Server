# MCP Server — Model Context Protocol

A full-stack application that gives LLMs an intelligent, secure context layer:
vector-based knowledge storage, dynamic context injection, an LLM proxy, and a
**Human-in-the-Loop (HITL)** safety review dashboard.

```
Client ──► POST /api/v1/interact ──► Context Engine (ChromaDB search)
                                        │
                                        ▼
                                  Augmented prompt
                                        │
                                        ▼
                                  LLM proxy (OpenAI-compatible)
                                        │
                                        ▼
                                  HITL Rule Engine
                                   ┌───┴───┐
                                 Safe    Flagged
                                   │        │
                                   ▼        ▼
                              Response  Review Dashboard
                                        (approve / reject / edit)
```

## Tech stack

| Layer      | Technology                                             |
|------------|--------------------------------------------------------|
| Backend    | Python 3.10+ · FastAPI · SQLAlchemy · PostgreSQL        |
| Vectors    | ChromaDB (embedded) + sentence-transformers embeddings  |
| Cache      | Redis (rate limiting)                                  |
| Auth       | JWT + role-based access (admin / reviewer / user)      |
| Frontend   | Next.js 14 · React · Tailwind CSS                      |
| Deploy     | Docker · docker-compose · nginx                        |

## Quick start (Docker)

```bash
cp .env.example .env          # set JWT_SECRET + MODEL_API_KEY
docker compose up -d --build
docker compose exec backend python seed_data.py
```

Then open:
- **Dashboard:** http://localhost:3000
- **API docs:**   http://localhost:8000/docs

## Quick start (local dev, no Docker)

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
python seed_data.py            # separate terminal

# Frontend
cd frontend
npm install
npm run dev                    # http://localhost:3000
```

The backend defaults to a zero-config SQLite database (`backend/.env`), so you can
run without Postgres for local development.

## Demo accounts (after seeding)

| Email                 | Password    | Role      |
|-----------------------|-------------|-----------|
| admin@mcp.local       | admin123    | admin     |
| reviewer@mcp.local    | reviewer123 | reviewer  |
| user@mcp.local        | user123     | user      |

## Features

- **Context management** — create contexts, ingest text/files, semantic search
- **Dynamic context injection** — relevant chunks auto-added to each model call
- **Model proxy** — single `/interact` endpoint, OpenAI-compatible, non-modifiable system prompt
- **HITL safety** — configurable rules (deny-list keywords, low confidence, random QA, harm intent)
- **Review workflow** — approve / reject / edit & approve flagged responses
- **Escalation** — reviewers can route uncertain reviews to a senior reviewer / SME (§2.3)
- **Result delivery** — callers poll `GET /interactions/{id}/result` for the final released response
- **Full audit trail** — every action logged with actor + timestamp
- **Admin** — user roles, safety-rule CRUD, aggregate stats
- **Rate limiting** — per-user Redis sliding window

## Documentation

- [API Reference](docs/API.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Product requirements](prd.md) · [Architecture](Architecture.md) · [Design](Design.md) · [Phases](Phases.md) · [Safety rules](Dev%20%26%20safety%20rules.md)

## Verification

```bash
bash scripts/smoke-test.sh            # hits login, contexts, stats, reviews
curl http://localhost:8000/health     # → {"status":"ok",...}
```

## License

Proprietary — internal use only.