"""FastAPI application factory for TenderIQ Bangladesh."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.csrf import CSRFMiddleware
from app.api.routes import ALL_ROUTERS
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, request_id_var

logger = logging.getLogger("tenderiq.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    settings.validate_for_runtime()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):  # type: ignore[no-untyped-def]
        from app.services.classification_service import get_classifier

        _, status = get_classifier()
        if not status.loaded:
            logger.warning("domain model not loaded: %s", status.error)
        yield
        print("DEBUG ENVIRONMENT:", settings.environment)

    app = FastAPI(
        title=settings.app_name,
        description="Tender intelligence and preliminary eligibility matching for Bangladesh e-GP tenders. Matching results are preliminary and do not guarantee eligibility.",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
    )

    # Order: request-id/logging (outermost) → CORS → CSRF → routes.
    app.add_middleware(CSRFMiddleware, settings=settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", settings.csrf_header_name, "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(rid[:64])
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid[:64]
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        logger.info(
            "request",
            extra={"method": request.method, "path": request.url.path, "status": response.status_code, "ms": round((time.perf_counter() - start) * 1000, 1)},
        )
        return response

    register_error_handlers(app)

    @app.exception_handler(RequestValidationError)
    async def _validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # Keep FastAPI's list shape so the frontend can map field errors; drop raw input values.
        detail = [{"loc": list(e.get("loc", [])), "msg": str(e.get("msg", "Invalid value")).removeprefix("Value error, "), "type": e.get("type")} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": detail, "code": "validation_error"})

    @app.exception_handler(OperationalError)
    async def _db_down(_request: Request, _exc: OperationalError) -> JSONResponse:
        logger.exception("database error")
        return JSONResponse(status_code=503, content={"detail": "The database is not reachable.", "code": "database_unavailable"})

    @app.exception_handler(Exception)
    async def _unhandled(_request: Request, _exc: Exception) -> JSONResponse:
        logger.exception("unhandled error")
        return JSONResponse(status_code=500, content={"detail": "An unexpected error occurred.", "code": "internal_error"})

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"service": settings.app_name, "docs": "/docs"}

    for router in ALL_ROUTERS:
        app.include_router(router)
    return app

app = create_app()
