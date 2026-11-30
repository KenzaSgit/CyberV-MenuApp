
import logging
import os
import re
import threading
from contextlib import asynccontextmanager
from datetime import datetime, time as datetime_time, timedelta
from time import perf_counter

import psycopg2
import redis
from fastapi import FastAPI, Request, Response, status
from fastapi.staticfiles import StaticFiles

from app import config
from app.routers import (
    admin,
    auth,
    caisse,
    commandes,
    cuisine,
    public,
    qr,
    salle,
    suivi,
    ws,
)
from app.seed import bootstrap


logger = logging.getLogger(__name__)

# Lightweight, process-local HTTP metrics.
_request_metrics = {
    "count": 0,
    "total_duration_seconds": 0.0,
}
_request_metrics_lock = threading.Lock()

# Tracking tokens must never appear in HTTP logs.
_TRACKING_TOKEN_PATTERN = re.compile(
    r"(/api/(?:commandes/suivi|suivi)/)[^/]+"
)


def _record_request(duration_seconds: float) -> None:
    """Record one completed HTTP request."""
    with _request_metrics_lock:
        _request_metrics["count"] += 1
        _request_metrics["total_duration_seconds"] += duration_seconds


def _request_metrics_snapshot() -> tuple[int, float]:
    """Return a consistent snapshot of the HTTP metrics."""
    with _request_metrics_lock:
        count = _request_metrics["count"]
        total_duration = _request_metrics["total_duration_seconds"]

    average_ms = total_duration / count * 1000 if count else 0.0
    return count, average_ms


def _safe_request_path(request: Request) -> str:
    """Return a route path without exposing private tracking tokens."""
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)

    if route_path:
        return route_path

    return _TRACKING_TOKEN_PATTERN.sub(
        r"\1{token}",
        request.url.path,
    )


# Run database setup when the application starts.
# Seed failures are reported but do not stop startup.
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        bootstrap()
    except Exception as e:
        print(f"[seed] ignoré : {e}")
    yield


app = FastAPI(title="CyberV Yummy API", lifespan=lifespan)


# HTTP request logging and metrics.
@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    started = perf_counter()

    try:
        response = await call_next(request)
    except Exception:
        duration = perf_counter() - started
        _record_request(duration)

        logger.exception(
            "HTTP request failed method=%s path=%s status=500 duration_ms=%.2f",
            request.method,
            _safe_request_path(request),
            duration * 1000,
        )
        raise

    duration = perf_counter() - started
    _record_request(duration)

    logger.info(
        "HTTP request method=%s path=%s status=%s duration_ms=%.2f",
        request.method,
        _safe_request_path(request),
        response.status_code,
        duration * 1000,
    )

    return response


# Check PostgreSQL and Redis independently.
@app.get("/health")
def health_check(response: Response):
    database_status = "connected"
    redis_status = "connected"

    try:
        from app.db import dsn

        conn = psycopg2.connect(
            dsn(),
            connect_timeout=3,
        )
        conn.close()

    except Exception:
        logger.exception("Health check: database connection failed")
        database_status = "unavailable"

    redis_client = None

    try:
        redis_client = redis.Redis.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379"),
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        redis_client.ping()

    except Exception:
        logger.exception("Health check: Redis connection failed")
        redis_status = "unavailable"

    finally:
        if redis_client is not None:
            try:
                redis_client.close()
            except Exception:
                logger.warning(
                    "Health check: Redis client cleanup failed",
                    exc_info=True,
                )

    if database_status == "unavailable" or redis_status == "unavailable":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

        return {
            "status": "ERROR",
            "database": database_status,
            "redis": redis_status,
        }

    return {
        "status": "OK",
        "database": database_status,
        "redis": redis_status,
    }


# Application metrics.
@app.get("/metrics")
def application_metrics():
    local_today = datetime.now(config.LOCAL_TZ).date()

    day_start = datetime.combine(
        local_today,
        datetime_time.min,
        tzinfo=config.LOCAL_TZ,
    )
    next_day_start = day_start + timedelta(days=1)

    from app.db import cursor

    with cursor() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) FILTER (
                    WHERE statut IN ('recue', 'en_preparation')
                ) AS orders_in_progress,
                COUNT(*) FILTER (
                    WHERE created_at >= %s
                      AND created_at < %s
                ) AS orders_today
            FROM commandes
            """,
            (day_start, next_day_start),
        )
        orders = cur.fetchone()

    request_count, average_response_time_ms = (
        _request_metrics_snapshot()
    )

    return {
        "orders_in_progress": int(orders["orders_in_progress"] or 0),
        "orders_today": int(orders["orders_today"] or 0),
        "request_count": request_count,
        "average_response_time_ms": round(
            average_response_time_ms,
            2,
        ),
    }


# Central router registration.
# Discuss any router change with the team before editing this section.
ROUTERS = (
    auth.router,
    public.router,
    commandes.router,
    admin.router,
    admin.staff,
    ws.router,
    suivi.router,
    cuisine.router,
    salle.router,
    caisse.router,
    qr.router,
)

for router in ROUTERS:
    app.include_router(router)


config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/uploads",
    StaticFiles(directory=config.UPLOAD_DIR),
    name="uploads",
)

# Always mounted last.
app.mount(
    "/",
    StaticFiles(
        directory=config.BASE_DIR / "frontend",
        html=True,
    ),
    name="frontend",
)
