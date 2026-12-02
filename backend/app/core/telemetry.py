import time
import logging
from contextvars import ContextVar
from typing import Dict, Any, Optional
from sqlalchemy import event
from sqlalchemy.engine import Engine
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("stocksense.perf")

# Request-scoped mutable metrics dictionary (shared across anyio worker threads)
_request_stats: ContextVar[Optional[Dict[str, Any]]] = ContextVar("_request_stats", default=None)


def setup_query_counter(engine: Engine) -> None:
    """
    Hooks into SQLAlchemy engine cursor execution to safely count queries
    and track database execution duration per request.
    """
    @event.listens_for(engine, "before_cursor_execute")
    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        context._query_start_time = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        duration = time.perf_counter() - getattr(context, "_query_start_time", time.perf_counter())
        stats = _request_stats.get(None)
        if stats is not None:
            stats["queries"] += 1
            stats["db_time"] += duration
            logger.info(f"   [SQL #{stats['queries']}] {duration:.3f}s: {statement[:160].strip()}")


class PerformanceTimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        stats = {"queries": 0, "db_time": 0.0}
        token = _request_stats.set(stats)
        start_time = time.perf_counter()

        try:
            response = await call_next(request)
        finally:
            total_duration = time.perf_counter() - start_time
            query_count = stats["queries"]
            db_duration = stats["db_time"]
            _request_stats.reset(token)

        # Inject safe performance headers
        response.headers["X-Process-Time"] = f"{total_duration:.4f}s"
        response.headers["X-DB-Queries"] = str(query_count)
        response.headers["X-DB-Time"] = f"{db_duration:.4f}s"

        path = request.url.path
        if request.url.query:
            path = f"{path}?{request.url.query}"

        logger.info(
            f"[PERF] {request.method} {path} -> {response.status_code} | "
            f"Total: {total_duration:.3f}s | DB Queries: {query_count} | DB Time: {db_duration:.3f}s"
        )

        return response
