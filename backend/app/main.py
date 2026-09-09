import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

from .api.v1 import admin, auth, contexts, ingestion, interact, reviews
from .config import settings
from .database import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
        title=settings.APP_NAME,
        description=(
                "Model Context Protocol Server — context management, LLM proxy, "
                "and human-in-the-loop safety review."
        ),
        version="1.0.0",
)

app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(contexts.router, prefix=settings.API_V1_PREFIX)
app.include_router(interact.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(ingestion.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)


@app.on_event("startup")
def on_startup():
        init_db()
        logger.info("MCP Server started. Docs at /docs")


@app.get("/health", tags=["health"])
def health():
        return {
                "status": "ok",
                "app": settings.APP_NAME,
                "version": "1.0.0",
        }


@app.get("/metrics", include_in_schema=False)
def metrics():
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)