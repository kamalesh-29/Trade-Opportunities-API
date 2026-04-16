"""
Trade Opportunities API — FastAPI Application Entry Point.

Initializes the FastAPI app, mounts middleware, registers routers,
and manages the application lifecycle (startup / shutdown).
"""

import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.middleware.auth import seed_demo_user
from app.middleware.rate_limiter import limiter, rate_limit_exceeded_handler
from app.middleware.session import SessionManager
from app.routers.analysis import init_services, router as analysis_router
from app.services.ai_analyzer import AIAnalyzer
from app.services.data_collector import DataCollector
from app.services.report_generator import ReportGenerator
from app.utils.logger import get_logger, setup_logging

settings = get_settings()

# ── Bootstrap logging ────────────────────────────────────────────────────────
setup_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)


# ── Application Lifespan ─────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage application startup and shutdown.

    On startup:
      - Initialize service singletons
      - Seed a demo user
      - Start the session cleanup loop

    On shutdown:
      - Stop background tasks
      - Log shutdown
    """
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    start_time = time.time()

    # Instantiate services
    data_collector = DataCollector()
    ai_analyzer = AIAnalyzer()
    report_generator = ReportGenerator(data_collector, ai_analyzer)
    session_manager = SessionManager()

    # Inject into router
    init_services(
        data_collector=data_collector,
        ai_analyzer=ai_analyzer,
        report_generator=report_generator,
        session_manager=session_manager,
        start_time=start_time,
    )

    # Seed demo user for quick testing
    demo_key = seed_demo_user()
    logger.info("Demo API key: %s", demo_key)
    logger.info("   Use header:  X-API-Key: %s", demo_key)

    # Start background session cleanup
    await session_manager.start_cleanup_loop(interval_seconds=300)

    logger.info("Application ready - listening on %s:%s", settings.HOST, settings.PORT)

    yield  # ── Application runs here ──

    # Shutdown
    session_manager.stop_cleanup_loop()
    logger.info("Application shutting down.")


# ── Create FastAPI App ───────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "A comprehensive API that analyzes Indian market sectors and provides "
        "detailed trade opportunity reports powered by AI. Covers export/import "
        "opportunities, regulatory landscape, risk analysis, and actionable "
        "recommendations."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "Trade Opportunities API",
        "url": "https://github.com/trade-opportunities-api",
    },
    license_info={
        "name": "MIT",
    },
)

# ── Middleware Stack ─────────────────────────────────────────────────────────

# CORS — allow all origins in dev; tighten in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)


# ── Request Logging Middleware ───────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every incoming request with method, path, and response time."""
    start = time.time()
    response = await call_next(request)
    elapsed_ms = (time.time() - start) * 1000
    logger.info(
        "%s %s -> %d (%.1fms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


# ── Global Exception Handler ────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler to prevent 500 errors from leaking stack traces."""
    logger.exception("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "error": "Internal server error",
            "detail": "An unexpected error occurred. Please try again later.",
        },
    )


# ── Register Routers ────────────────────────────────────────────────────────
app.include_router(analysis_router, prefix="", tags=["Trade Analysis"])


# ── Root Endpoint ────────────────────────────────────────────────────────────
@app.get("/", tags=["System"], summary="API Welcome")
async def root():
    """Welcome endpoint with basic API information."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": (
            "Analyze Indian market sectors for trade opportunities. "
            "Visit /docs for interactive API documentation."
        ),
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "sectors": "/sectors",
            "analyze": "/analyze/{sector}",
            "register": "/auth/register",
            "login": "/auth/login",
        },
    }
