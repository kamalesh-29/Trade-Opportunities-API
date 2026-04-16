"""
Analysis router for Trade Opportunities API.

Contains all endpoints related to sector analysis, sector listing,
authentication, and health checks.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter

from app.config import get_settings
from app.middleware.auth import (
    get_current_user,
    login_user,
    register_user,
)
from app.middleware.rate_limiter import limiter
from app.middleware.session import SessionManager
from app.models.requests import LoginRequest, RegisterRequest
from app.models.responses import (
    AnalysisResponse,
    AuthResponse,
    ErrorResponse,
    HealthResponse,
    SectorListResponse,
)
from app.services.ai_analyzer import AIAnalysisError, AIAnalyzer
from app.services.data_collector import DataCollectionError, DataCollector
from app.services.report_generator import ReportGenerator
from app.utils.logger import get_logger
from app.utils.validators import (
    ALLOWED_SECTORS,
    SECTOR_DISPLAY_NAMES,
    get_display_name,
    validate_sector,
)

logger = get_logger(__name__)
settings = get_settings()

# ── Router instance ──────────────────────────────────────────────────────────
router = APIRouter()

# ── Shared service singletons (initialized in main.py lifespan) ──────────────
_data_collector: Optional[DataCollector] = None
_ai_analyzer: Optional[AIAnalyzer] = None
_report_generator: Optional[ReportGenerator] = None
_session_manager: Optional[SessionManager] = None
_start_time: float = 0.0


def init_services(
    data_collector: DataCollector,
    ai_analyzer: AIAnalyzer,
    report_generator: ReportGenerator,
    session_manager: SessionManager,
    start_time: float,
) -> None:
    """Inject service instances from app lifespan."""
    global _data_collector, _ai_analyzer, _report_generator, _session_manager, _start_time
    _data_collector = data_collector
    _ai_analyzer = ai_analyzer
    _report_generator = report_generator
    _session_manager = session_manager
    _start_time = start_time


# ═════════════════════════════════════════════════════════════════════════════
# Health & Info Endpoints
# ═════════════════════════════════════════════════════════════════════════════


@router.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Health check",
    description="Returns application health status, version, and uptime.",
)
async def health_check() -> HealthResponse:
    """Return the current health status of the API."""
    import time

    uptime = time.time() - _start_time if _start_time else 0.0
    return HealthResponse(
        status="healthy",
        version=settings.APP_VERSION,
        uptime_seconds=round(uptime, 2),
    )


@router.get(
    "/sectors",
    response_model=SectorListResponse,
    tags=["Information"],
    summary="List supported sectors",
    description="Returns all sectors available for analysis.",
)
async def list_sectors() -> SectorListResponse:
    """Return a list of all supported sectors with display names."""
    return SectorListResponse(
        status="success",
        sectors=SECTOR_DISPLAY_NAMES,
        total=len(SECTOR_DISPLAY_NAMES),
    )


# ═════════════════════════════════════════════════════════════════════════════
# Authentication Endpoints
# ═════════════════════════════════════════════════════════════════════════════


@router.post(
    "/auth/register",
    response_model=AuthResponse,
    tags=["Authentication"],
    summary="Register a new user",
    description="Create a new account and receive an API key for authenticated access.",
    status_code=status.HTTP_201_CREATED,
)
async def register(body: RegisterRequest) -> AuthResponse:
    """Register a new user and return an API key."""
    try:
        api_key = register_user(body.username, body.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    return AuthResponse(
        status="success",
        message=f"User '{body.username}' registered successfully.",
        api_key=api_key,
    )


@router.post(
    "/auth/login",
    response_model=AuthResponse,
    tags=["Authentication"],
    summary="Login and retrieve API key",
    description="Authenticate with username/password to get your API key.",
)
async def login(body: LoginRequest) -> AuthResponse:
    """Authenticate a user and return their API key."""
    try:
        api_key = login_user(body.username, body.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        )
    return AuthResponse(
        status="success",
        message="Login successful.",
        api_key=api_key,
    )


# ═════════════════════════════════════════════════════════════════════════════
# Core Analysis Endpoint
# ═════════════════════════════════════════════════════════════════════════════


@router.get(
    "/analyze/{sector}",
    response_model=AnalysisResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid sector name"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        503: {"model": ErrorResponse, "description": "Service unavailable"},
    },
    tags=["Analysis"],
    summary="Analyze a sector for trade opportunities",
    description=(
        "Accepts a sector name and returns a comprehensive markdown report "
        "covering market landscape, trade opportunities, key players, "
        "regulatory environment, risk analysis, and recommendations."
    ),
)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def analyze_sector(
    request: Request,
    sector: str,
    refresh: bool = Query(
        False,
        description="Set to true to bypass cache and generate a fresh report.",
    ),
    user: Dict[str, Any] = Depends(get_current_user),
) -> AnalysisResponse:
    """
    Generate a trade opportunities analysis report for the given sector.

    **Supported sectors**: pharmaceuticals, technology, agriculture,
    manufacturing, automotive, textiles, fmcg, banking, renewable_energy,
    retail, chemicals, infrastructure, telecom, healthcare, defense,
    electronics, food_processing, logistics, real_estate, education.

    The response includes a full markdown report with executive summary,
    market statistics, opportunities, risk analysis, and recommendations.
    """
    # ── Validate sector ──────────────────────────────────────────────
    is_valid, result = validate_sector(sector)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result,
        )
    normalized_sector = result

    # ── Session tracking ─────────────────────────────────────────────
    user_id = user.get("username", "anonymous")
    session_id = request.headers.get("X-Session-ID")
    session_id = _session_manager.get_or_create_session(user_id, session_id)
    _session_manager.record_request(session_id, normalized_sector, "/analyze")

    logger.info(
        "Analysis requested: sector=%s, user=%s, session=%s, refresh=%s",
        normalized_sector,
        user_id,
        session_id[:8],
        refresh,
    )

    # ── Clear cache if refresh requested ─────────────────────────────
    if refresh:
        _data_collector.clear_sector_cache(normalized_sector)
        _ai_analyzer.clear_cache()
        logger.info("Cache cleared for sector %s (refresh=true)", normalized_sector)

    # ── Generate report ──────────────────────────────────────────────
    try:
        response = await _report_generator.generate_report(normalized_sector)
    except DataCollectionError as exc:
        logger.error("Data collection failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to collect market data: {exc}",
        )
    except AIAnalysisError as exc:
        logger.error("AI analysis failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI analysis service unavailable: {exc}",
        )
    except Exception as exc:
        logger.exception("Unexpected error during analysis: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred. Please try again.",
        )

    return response


# ═════════════════════════════════════════════════════════════════════════════
# Session Info Endpoint
# ═════════════════════════════════════════════════════════════════════════════


@router.get(
    "/session/stats",
    tags=["System"],
    summary="Session statistics",
    description="Returns current session store statistics.",
)
async def session_stats(
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return session management statistics."""
    return {
        "status": "success",
        **_session_manager.get_stats(),
    }
