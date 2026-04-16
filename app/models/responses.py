"""
Pydantic response models for the Trade Opportunities API.
"""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


class ReportMetadata(BaseModel):
    """Metadata about the generated analysis report."""

    data_sources: List[str] = Field(
        default_factory=list,
        description="List of data sources used for the analysis.",
    )
    analysis_model: str = Field(
        default="gemini-1.5-flash",
        description="AI model used for the analysis.",
    )
    confidence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confidence score of the analysis (0.0 - 1.0).",
    )
    cached: bool = Field(
        default=False,
        description="Whether this report was served from cache.",
    )


class AnalysisResponse(BaseModel):
    """Structured response for a sector analysis request."""

    status: str = Field(
        default="success",
        description="Request status.",
    )
    sector: str = Field(
        ...,
        description="Sector that was analyzed.",
    )
    sector_display_name: str = Field(
        ...,
        description="Human-readable sector name.",
    )
    generated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the report was generated (UTC).",
    )
    report_markdown: str = Field(
        ...,
        description="Full analysis report in markdown format.",
    )
    metadata: ReportMetadata = Field(
        default_factory=ReportMetadata,
        description="Report metadata.",
    )


class ErrorResponse(BaseModel):
    """Standard error response."""

    status: str = Field(default="error")
    error: str = Field(..., description="Short error description.")
    detail: Optional[str] = Field(
        default=None,
        description="Detailed error information.",
    )


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    version: str = ""
    uptime_seconds: float = 0.0


class AuthResponse(BaseModel):
    """Authentication response with API key or JWT."""

    status: str = "success"
    message: str = ""
    api_key: Optional[str] = None
    access_token: Optional[str] = None
    token_type: str = "bearer"


class SectorListResponse(BaseModel):
    """Response listing all supported sectors."""

    status: str = "success"
    sectors: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of sector_key → display_name.",
    )
    total: int = 0
