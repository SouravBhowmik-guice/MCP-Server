"""Application Prometheus metrics.

Backed by prometheus_client's default registry (exported at /metrics). Adds
application-level signals the stub endpoint lacked: request latency, interaction
outcomes, HITL review decisions, rate-limit rejections, model-call health, and
queue depth.
"""
import time

from prometheus_client import Counter, Gauge, Histogram

# ── HTTP ingress ────────────────────────────────────────────────────
HTTP_REQUESTS = Counter(
        "mcp_http_requests_total",
        "HTTP requests processed",
        ["method", "route", "status"],
)
HTTP_DURATION = Histogram(
        "mcp_http_request_duration_seconds",
        "HTTP request duration in seconds",
        ["method", "route"],
        buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0),
)

# ── Interactions (the core /interact flow) ───────────────────────────
INTERACTIONS = Counter(
        "mcp_interactions_total",
        "Interactions by terminal outcome",
        ["outcome"],  # completed | pending_review | error
)
INTERACTION_DURATION = Histogram(
        "mcp_interaction_duration_seconds",
        "End-to-end /interact processing time",
        buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0),
)
FLAGGED_INTERACTIONS = Counter(
        "mcp_interactions_flagged_total",
        "Interactions that triggered a HITL flag (by flag source category)",
        ["reason"],
)

# ── Model proxy health ───────────────────────────────────────────────
MODEL_CALLS = Counter(
        "mcp_model_calls_total",
        "Model proxy calls",
        ["status"],  # success | error
)
MODEL_DURATION = Histogram(
        "mcp_model_call_duration_seconds",
        "Model proxy call latency",
        buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0),
)

# ── HITL review workflow ─────────────────────────────────────────────
REVIEW_DECISIONS = Counter(
        "mcp_review_decisions_total",
        "Review decisions made",
        ["decision"],  # approve | reject | edit | escalate
)
REVIEW_QUEUE_DEPTH = Gauge(
        "mcp_review_queue_depth",
        "Pending reviews awaiting a human decision (not escalated)",
)
ESCALATED_QUEUE_DEPTH = Gauge(
        "mcp_review_escalated_queue_depth",
        "Escalated (senior-reviewer) reviews awaiting a decision",
)

# ── RL ingest / vector store ─────────────────────────────────────────
RATE_LIMIT_REJECTIONS = Counter(
        "mcp_rate_limit_rejections_total",
        "Requests rejected by the rate limiter",
        ["scope"],
)
INGESTED_CHUNKS = Counter(
        "mcp_ingested_chunks_total",
        "Vector chunks indexed at ingestion",
)
CONTEXT_CHUNKS = Gauge(
        "mcp_context_chunks",
        "Current chunk count per context (label: context_id)",
        ["context_id"],
)
SEARCH_CACHE = Counter(
        "mcp_search_cache_total",
        "Semantic-search cache lookups by outcome",
        ["result"],  # hit | miss
)
WEBHOOK_DELIVERIES = Counter(
        "mcp_webhook_deliveries_total",
        "Webhook deliveries by result",
        ["result"],  # success | error
)


class _Timer:
        """Context manager recording elapsed seconds into a Histogram."""

        def __init__(self, histogram: Histogram, labels: dict | None = None):
                self._hist = histogram
                self._labels = labels or {}
                self._start = time.perf_counter()

        def __enter__(self):
                return self

        def __exit__(self, exc_type, exc, tb):
                elapsed = time.perf_counter() - self._start
                if self._labels:
                        self._hist.labels(**self._labels).observe(elapsed)
                else:
                        self._hist.observe(elapsed)
                return False


def duration(histogram: Histogram, **labels) -> _Timer:
        """Timer context manager, e.g. `with duration(MODEL_DURATION, status=...)`."""
        return _Timer(histogram, labels)