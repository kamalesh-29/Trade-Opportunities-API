"""
AI analysis service using Google Gemini API.

Sends collected market data to Gemini and returns a structured
markdown analysis report with retry logic and caching.
"""

import asyncio
import time
from typing import Any, Dict, Optional

import warnings
warnings.filterwarnings("ignore", category=FutureWarning, module="google.generativeai")

import google.generativeai as genai
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.utils.logger import get_logger
from app.utils.validators import get_display_name

logger = get_logger(__name__)
settings = get_settings()


class AIAnalysisError(Exception):
    """Raised when the AI analysis fails after all retries."""
    pass


class AIAnalyzer:
    """
    Google Gemini-powered market analysis engine.

    Constructs expert prompts from collected data and generates
    comprehensive trade opportunity reports.
    """

    def __init__(self) -> None:
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timestamps: Dict[str, float] = {}
        self._model: Optional[genai.GenerativeModel] = None
        self._configure_gemini()

    def _configure_gemini(self) -> None:
        """Initialize the Gemini client with the configured API key."""
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            logger.warning(
                "GEMINI_API_KEY is not set. AI analysis will use fallback reports."
            )
            return
        try:
            genai.configure(api_key=api_key)
            self._model = genai.GenerativeModel(
                model_name=settings.GEMINI_MODEL,
                generation_config=genai.GenerationConfig(
                    max_output_tokens=settings.MAX_TOKENS,
                    temperature=settings.TEMPERATURE,
                ),
            )
            logger.info("Gemini model configured: %s", settings.GEMINI_MODEL)
        except Exception as exc:
            logger.error("Failed to configure Gemini: %s", exc)
            self._model = None

    def _is_cache_valid(self, key: str) -> bool:
        """Check if a cached AI response is still within its TTL."""
        if key not in self._cache_timestamps:
            return False
        age = time.time() - self._cache_timestamps[key]
        return age < settings.AI_CACHE_TTL

    async def analyze_sector(
        self,
        sector: str,
        collected_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Generate an AI-powered analysis for the given sector.

        Args:
            sector: Normalized sector name.
            collected_data: Aggregated data from DataCollector.

        Returns:
            Dictionary with:
            - report_markdown: Full markdown report
            - model_used: Name of the model
            - confidence_score: Estimated confidence (0-1)
            - cached: Whether the result was from cache

        Raises:
            AIAnalysisError: If the analysis fails after retries.
        """
        cache_key = f"ai_analysis:{sector}"
        if self._is_cache_valid(cache_key):
            logger.info("Returning cached AI analysis for sector: %s", sector)
            cached = self._cache[cache_key].copy()
            cached["cached"] = True
            return cached

        display_name = get_display_name(sector)
        prompt = self._build_prompt(sector, display_name, collected_data)

        if self._model is None:
            logger.warning("Gemini model not available — using fallback report.")
            result = self._generate_fallback_report(sector, display_name, collected_data)
        else:
            result = await self._call_gemini(prompt, sector)

        # Cache the result
        self._cache[cache_key] = result
        self._cache_timestamps[cache_key] = time.time()

        return result

    def _build_prompt(
        self,
        sector: str,
        display_name: str,
        collected_data: Dict[str, Any],
    ) -> str:
        """Construct the analysis prompt for Gemini."""

        # Summarize collected data into prompt context
        context_parts: list[str] = []

        # Search results
        search_results = collected_data.get("search_results", [])
        if search_results:
            context_parts.append("### Recent Web Search Results")
            for i, r in enumerate(search_results[:10], 1):
                context_parts.append(
                    f"{i}. **{r.get('title', 'N/A')}**: {r.get('body', 'N/A')}"
                )

        # News
        news = collected_data.get("news", [])
        if news:
            context_parts.append("\n### Recent News Articles")
            for i, n in enumerate(news[:8], 1):
                date_str = n.get("date", "")
                context_parts.append(
                    f"{i}. [{n.get('title', 'N/A')}] ({date_str}): "
                    f"{n.get('body', 'N/A')}"
                )

        # Domain-specific
        domain_data = collected_data.get("domain_specific", [])
        if domain_data:
            context_parts.append("\n### Industry & Government Sources")
            for i, d in enumerate(domain_data[:6], 1):
                context_parts.append(
                    f"{i}. **{d.get('source', 'Web')}** — {d.get('title', 'N/A')}: "
                    f"{d.get('body', 'N/A')}"
                )

        collected_context = "\n".join(context_parts) if context_parts else (
            "No specific data was collected. Please use your training knowledge "
            "to provide the most current and accurate analysis possible."
        )

        prompt = f"""You are a senior market analysis expert specializing in Indian trade opportunities and international commerce. You have decades of experience advising businesses and governments on trade strategy.

Analyze the **{display_name}** sector in India and produce a comprehensive, data-driven trade analysis report.

## Current Market Data & Intelligence
{collected_context}

## Report Requirements
Generate a detailed analysis report in **well-structured Markdown** covering ALL of the following sections. Each section must be substantive with specific data points, numbers, and actionable insights.

### Required Sections:

1. **Executive Summary** (2-3 paragraphs)
   - High-level overview of the sector's current state in India
   - Key opportunity highlights and market trajectory

2. **Current Market Landscape**
   - Market size (in USD/INR) with source attribution
   - Year-over-year growth rate and CAGR projections
   - Key statistics and market segmentation
   - Comparison with global benchmarks

3. **Trade Opportunities**
   - **Export Opportunities**: Top destination countries, high-demand products, competitive advantages
   - **Import Opportunities**: Key imports, dependency areas, substitution potential
   - **Emerging Markets**: New trade corridors, untapped geographies
   - **Product Categories**: Specific product lines with highest trade potential

4. **Key Players**
   - Major Indian companies with estimated market share
   - Key international competitors and partners
   - Recent M&A activity, partnerships, and investments

5. **Regulatory Environment**
   - Recent government policies (2024-2025)
   - Trade agreements and tariff structures
   - Compliance requirements for exporters/importers
   - Government incentives and schemes (PLI, Make in India, etc.)

6. **Risk Analysis**
   - Market risks (demand volatility, price fluctuations)
   - Regulatory and compliance risks
   - Geopolitical and supply chain risks
   - Currency and macroeconomic risks
   - Risk mitigation strategies

7. **Recommendations** (5-7 actionable bullet points)
   - Specific, implementable strategies for businesses
   - Short-term (0-6 months) and medium-term (6-18 months) actions

8. **Data Sources**
   - List all data sources referenced in the analysis
   - Include relevant government portals, industry bodies, and research firms

Format the output as clean, professional Markdown with:
- Clear section headers using ## and ###
- Bullet points and numbered lists where appropriate
- Bold text for key figures and emphasis
- Tables where data comparison is useful
- Current 2024-2025 data wherever possible

Focus exclusively on the Indian market context. Be specific with numbers, percentages, and company names. Avoid vague generalizations."""

        return prompt

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def _call_gemini(
        self, prompt: str, sector: str
    ) -> Dict[str, Any]:
        """
        Call the Gemini API with retry logic.

        Uses exponential backoff: 2s, 4s, 8s between retries.
        """
        try:
            logger.info("Calling Gemini API for sector: %s", sector)

            # Run the synchronous Gemini call in a thread pool
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self._model.generate_content(prompt),
            )

            if not response or not response.text:
                raise AIAnalysisError("Gemini returned an empty response.")

            report_text = response.text
            logger.info(
                "Gemini response received for %s — %d characters",
                sector,
                len(report_text),
            )

            return {
                "report_markdown": report_text,
                "model_used": settings.GEMINI_MODEL,
                "confidence_score": 0.85,
                "cached": False,
            }

        except AIAnalysisError:
            raise
        except Exception as exc:
            logger.error("Gemini API call failed: %s", exc)
            raise AIAnalysisError(f"AI analysis failed: {exc}") from exc

    def _generate_fallback_report(
        self,
        sector: str,
        display_name: str,
        collected_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Generate a basic report from collected data when Gemini is unavailable.
        """
        search_results = collected_data.get("search_results", [])
        news = collected_data.get("news", [])
        domain_data = collected_data.get("domain_specific", [])

        # Build markdown from raw data
        sections: list[str] = []
        sections.append(f"# Trade Opportunities Analysis: {display_name} Sector — India\n")
        sections.append(
            f"## Executive Summary\n\n"
            f"This report provides an overview of the **{display_name}** sector "
            f"in India based on aggregated web intelligence. The analysis covers "
            f"current market trends, trade opportunities, key players, and "
            f"regulatory developments.\n\n"
            f"> **Note:** This report was generated without AI augmentation due to "
            f"API unavailability. Data is sourced directly from web search results "
            f"and may require further interpretation.\n"
        )

        # Market intelligence from search
        if search_results:
            sections.append("## Current Market Intelligence\n")
            for r in search_results[:8]:
                sections.append(f"- **{r.get('title', 'N/A')}**: {r.get('body', 'N/A')}")
            sections.append("")

        # Recent news
        if news:
            sections.append("## Recent News & Developments\n")
            for n in news[:6]:
                date_str = f" ({n['date']})" if n.get("date") else ""
                sections.append(
                    f"- **{n.get('title', 'N/A')}**{date_str}: {n.get('body', 'N/A')}"
                )
            sections.append("")

        # Domain-specific
        if domain_data:
            sections.append("## Industry & Government Sources\n")
            for d in domain_data[:5]:
                sections.append(
                    f"- **{d.get('source', 'Web')}** — {d.get('title', 'N/A')}: "
                    f"{d.get('body', 'N/A')}"
                )
            sections.append("")

        # Recommendations placeholder
        sections.append(
            "## Recommendations\n\n"
            "- Conduct deeper analysis with specialized trade databases\n"
            "- Monitor government policy announcements via commerce.gov.in\n"
            "- Engage with industry bodies (FICCI, CII) for sector-specific insights\n"
            "- Evaluate export incentive schemes under the Foreign Trade Policy 2023-2028\n"
            "- Assess supply chain resilience and diversification opportunities\n"
        )

        # Sources
        sources = collected_data.get("sources", [])
        if sources:
            sections.append("## Data Sources\n")
            for s in sources:
                sections.append(f"- {s}")

        return {
            "report_markdown": "\n".join(sections),
            "model_used": "fallback (no AI)",
            "confidence_score": 0.4,
            "cached": False,
        }

    def clear_cache(self) -> None:
        """Clear the AI response cache."""
        self._cache.clear()
        self._cache_timestamps.clear()
        logger.info("AI analyzer cache cleared.")
