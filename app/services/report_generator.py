"""
Report generation service for Trade Opportunities API.

Orchestrates data collection and AI analysis, then assembles
the final structured report with metadata.
"""

import time
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.config import get_settings
from app.models.responses import AnalysisResponse, ReportMetadata
from app.services.ai_analyzer import AIAnalyzer, AIAnalysisError
from app.services.data_collector import DataCollectionError, DataCollector
from app.utils.logger import get_logger
from app.utils.validators import get_display_name

logger = get_logger(__name__)
settings = get_settings()


class ReportGenerationError(Exception):
    """Raised when report generation fails."""
    pass


class ReportGenerator:
    """
    Orchestrates the end-to-end report generation pipeline.

    Workflow:
      1. Collect data from multiple web sources (DataCollector)
      2. Send data to AI for analysis (AIAnalyzer)
      3. Assemble and return a structured AnalysisResponse
    """

    def __init__(
        self,
        data_collector: DataCollector,
        ai_analyzer: AIAnalyzer,
    ) -> None:
        self._data_collector = data_collector
        self._ai_analyzer = ai_analyzer

    async def generate_report(self, sector: str) -> AnalysisResponse:
        """
        Generate a complete analysis report for the given sector.

        Args:
            sector: Normalized sector name.

        Returns:
            Fully populated AnalysisResponse.

        Raises:
            DataCollectionError: If data gathering fails.
            AIAnalysisError: If AI analysis fails.
            ReportGenerationError: For unexpected pipeline errors.
        """
        start_time = time.time()
        display_name = get_display_name(sector)

        logger.info("Starting report generation for sector: %s", sector)

        # Step 1 — Collect data
        try:
            collected_data = await self._data_collector.collect_sector_data(sector)
        except DataCollectionError:
            raise
        except Exception as exc:
            logger.error("Unexpected data collection error: %s", exc)
            raise DataCollectionError(
                f"Failed to collect data for {display_name}: {exc}"
            ) from exc

        # Step 2 — AI analysis
        try:
            analysis_result = await self._ai_analyzer.analyze_sector(
                sector, collected_data
            )
        except AIAnalysisError:
            raise
        except Exception as exc:
            logger.error("Unexpected AI analysis error: %s", exc)
            raise AIAnalysisError(
                f"Failed to analyze {display_name}: {exc}"
            ) from exc

        # Step 3 — Assemble response
        report_markdown = analysis_result.get("report_markdown", "")
        report_markdown = self._add_report_footer(
            report_markdown, sector, display_name
        )

        sources: List[str] = collected_data.get("sources", [])
        is_cached = (
            collected_data.get("from_cache", False)
            or analysis_result.get("cached", False)
        )

        metadata = ReportMetadata(
            data_sources=sources,
            analysis_model=analysis_result.get("model_used", "unknown"),
            confidence_score=analysis_result.get("confidence_score", 0.0),
            cached=is_cached,
        )

        elapsed = time.time() - start_time
        logger.info(
            "Report generated for %s in %.2f seconds (cached=%s)",
            sector,
            elapsed,
            is_cached,
        )

        return AnalysisResponse(
            status="success",
            sector=sector,
            sector_display_name=display_name,
            generated_at=datetime.now(timezone.utc),
            report_markdown=report_markdown,
            metadata=metadata,
        )

    @staticmethod
    def _add_report_footer(
        markdown: str,
        sector: str,
        display_name: str,
    ) -> str:
        """Append report metadata footer to the markdown."""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        footer = (
            f"\n\n---\n\n"
            f"## Report Metadata\n\n"
            f"| Field | Value |\n"
            f"|-------|-------|\n"
            f"| **Sector** | {display_name} |\n"
            f"| **Generated At** | {timestamp} |\n"
            f"| **Analysis Version** | {settings.APP_VERSION} |\n"
            f"| **API** | {settings.APP_NAME} |\n"
        )
        return markdown + footer
