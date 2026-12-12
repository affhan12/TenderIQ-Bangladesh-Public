"""FastAPI application factory for TenderIQ Bangladesh."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError

from app.api.csrf import CSRFMiddleware
from app.api.routes import ALL_ROUTERS
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, request_id_var

logger = logging.getLogger("tenderiq.api")


def _start_worker_thread(settings: Settings) -> tuple[threading.Thread, threading.Event]:
    """Run the PDF extraction worker inside the API process (single-service hosting)."""
    stop = threading.Event()

    def loop() -> None:
        from app.core.database import SessionLocal
        from app.services import job_service
        from app.workers import pdf_worker

        try:
            with SessionLocal() as db:
                job_service.requeue_stale(db)
        except Exception:
            logger.exception("worker: could not re-queue stale jobs")
        logger.info("worker thread started", extra={"poll_seconds": settings.worker_poll_seconds})
        while not stop.is_set():
            try:
                busy = pdf_worker.run_one(settings)
            except Exception:
                logger.exception("worker loop error")
                busy = False
            if not busy:
                stop.wait(settings.worker_poll_seconds)

    thread = threading.Thread(target=loop, name="pdf-worker", daemon=True)
    thread.start()
    return thread, stop


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built React app from the same origin as the API (client-side routes fall back to index.html)."""
    root = dist.resolve()
    index = root / "index.html"
    if (root / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> Response:
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found.", "code": "not_found"})
        candidate = (root / full_path).resolve()
        if full_path and root in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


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
        worker = _start_worker_thread(settings) if settings.run_worker_in_api else None
        yield
        if worker is not None:
            thread, stop = worker
            stop.set()
            thread.join(timeout=10)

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

    for router in ALL_ROUTERS:
        app.include_router(router)

    dist = settings.frontend_dist_dir
    if dist is not None and (dist / "index.html").is_file():
        _mount_frontend(app, dist)
    else:

        @app.get("/", include_in_schema=False)
        def root() -> dict[str, str]:
            return {"service": settings.app_name, "docs": "/docs"}

    return app
