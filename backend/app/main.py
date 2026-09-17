import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

from .api.v1 import admin, auth, contexts, events, ingestion, interact, interactions, reviews
from .config import settings
from .database import SessionLocal, init_db
from .services.metrics import HTTP_DURATION, HTTP_REQUESTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
        # Startup: ensure tables exist (Alembic-managed in production).
        init_db()
        # Async ingestion: surface jobs left mid-flight by a prior crash.
        from .services.ingestion_worker import mark_interrupted_on_startup, shutdown_pool

        interrupted = mark_interrupted_on_startup()
        if interrupted:
                logger.warning("Marked %d interrupted ingestion jobs as failed "
                               "(server was restarted mid-processing)", interrupted)
        purge_task = None
        if settings.PURGE_ENABLED:
                # Periodic retention purge (PURGE_INTERVAL_HOURS), plus a run
                # at boot to clear anything that aged out while down.
                purge_task = asyncio.create_task(_purge_loop())
                logger.info("Periodic retention purge enabled (every %s h)",
                            settings.PURGE_INTERVAL_HOURS)
        logger.info("MCP Server started. Docs at /docs")
        try:
                yield
        finally:
                if purge_task:
                        purge_task.cancel()
                        try:
                                await purge_task
                        except asyncio.CancelledError:
                                pass
                shutdown_pool()
                from .services.events import shutdown_webhooks
                shutdown_webhooks()
        logger.info("MCP Server shutting down")


async def _purge_loop() -> None:
        """Run purge_old_records() + orphan-collection cleanup periodically."""
        from .services.maintenance import purge_old_records, purge_orphaned_collections

        while True:
                try:
                        db = SessionLocal()
                        try:
                                summary = purge_old_records(db)
                                orphans = purge_orphaned_collections()
                                logger.info("Purge sweep: %s; orphaned collections dropped: %s",
                                            summary, orphans)
                        finally:
                                db.close()
                except Exception:
                        logger.exception("Scheduled purge failed")
                await asyncio.sleep(settings.PURGE_INTERVAL_HOURS * 3600)


app = FastAPI(
        title=settings.APP_NAME,
        description=(
                "Model Context Protocol Server — context management, LLM proxy, "
                "and human-in-the-loop safety review."
        ),
        version="1.0.0",
        lifespan=lifespan,
)

app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request, call_next):
        """Record request count + latency per route (method, route, status)."""
        start = time.perf_counter()
        try:
                response = await call_next(request)
        except Exception:
                # Record the failure with a 500 status before re-raising
                HTTP_REQUESTS.labels(
                        method=request.method,
                        route=_route_path(request),
                        status="500",
                ).inc()
                raise
        elapsed = time.perf_counter() - start
        HTTP_DURATION.labels(
                method=request.method, route=_route_path(request)
        ).observe(elapsed)
        HTTP_REQUESTS.labels(
                method=request.method,
                route=_route_path(request),
                status=str(response.status_code),
        ).inc()
        return response


def _route_path(request) -> str:
        """Best-effort route template (e.g. /api/v1/reviews/{review_id}), else raw path."""
        route = request.scope.get("route")
        if route is not None and hasattr(route, "path"):
                return route.path
        return request.url.path

# Routers
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(contexts.router, prefix=settings.API_V1_PREFIX)
app.include_router(interact.router, prefix=settings.API_V1_PREFIX)
app.include_router(interactions.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(ingestion.router, prefix=settings.API_V1_PREFIX)
app.include_router(events.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)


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