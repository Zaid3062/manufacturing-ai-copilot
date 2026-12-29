"""FastAPI application factory and lightweight HTTP infrastructure."""

import logging
from collections import deque
from contextlib import asynccontextmanager
from threading import Lock
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.database.models import Base
from app.database.seed import seed
from app.database.session import database


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logger = configure_logging(settings.log_level)

    engine, sessions = database(settings.database_url)
    @asynccontextmanager
    async def lifespan(app):
        if settings.app_env in {"production", "staging"} and (settings.demo_auth or settings.seed_demo or settings.auto_init_db):
            raise RuntimeError("Disable demo authentication, seeding and automatic schema initialization outside local development")
        if settings.auto_init_db:
            with engine.begin() as conn:
                if engine.dialect.name == "postgresql":
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                Base.metadata.create_all(conn)
        if settings.seed_demo and settings.app_env != "test":
            with sessions() as db:
                seed(db, settings)
        yield
        engine.dispose()

    application = FastAPI(
        lifespan=lifespan,
        title=settings.app_name,
        version="1.0.0",
        description="Factory knowledge and troubleshooting API. Synthetic training data only.",
    )

    application.state.settings = settings
    application.state.engine = engine
    application.state.sessions = sessions
    application.state.metrics = deque(maxlen=2000)
    application.state.metrics_lock = Lock()

    if settings.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "Authorization", "X-Request-ID", "X-Demo-Role"],
            expose_headers=["X-Request-ID"],
        )

    @application.middleware("http")
    async def request_logging(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = str(uuid4())
        request.state.request_id = request_id
        started = perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            logging.getLogger("manufacturing_copilot").exception(
                "unhandled_request_exception",
                extra={"request_id": request_id, "path": request.url.path},
            )
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": request_id},
            )

        latency_ms = round((perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        with application.state.metrics_lock:
            application.state.metrics.append((latency_ms, response.status_code))
        logger.info(
            "http_request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        return response

    application.include_router(api_router)
    return application


app = create_app()
