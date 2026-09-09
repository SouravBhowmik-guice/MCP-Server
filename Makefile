.PHONY: help dev-backend dev-frontend seed up down build logs clean

help:
	@echo "MCP Server — developer commands"
	@echo "  make dev-backend   Run FastAPI backend with uvicorn (port 8000)"
	@echo "  make dev-frontend  Run Next.js frontend dev server (port 3000)"
	@echo "  make seed          Seed demo data into the database"
	@echo "  make up            docker compose up -d --build (full stack)"
	@echo "  make down          docker compose down"
	@echo "  make build         Build all docker images"
	@echo "  make logs          Tail docker compose logs"
	@echo "  make clean         Stop compose and remove volumes"

dev-backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

seed:
	cd backend && python seed_data.py

up:
	docker compose up -d --build

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f

clean:
	docker compose down -v
	rm -rf backend/chroma_data