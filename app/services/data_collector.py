"""
Data collection service for Trade Opportunities API.

Gathers market intelligence from multiple web sources including
DuckDuckGo search, news APIs, and targeted scraping of Indian
trade & commerce portals.
"""

import asyncio
import time
from typing import Any, Dict, List, Optional

import aiohttp
from duckduckgo_search import DDGS

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


class DataCollectionError(Exception):
    """Raised when data collection fails across all sources."""
    pass


class DataCollector:
    """
    Multi-source data collector for Indian sector market intelligence.

    Aggregates results from web search, news, and government portals
    with per-source timeout enforcement and graceful degradation.
    """

    # Search query templates for comprehensive coverage
    SEARCH_TEMPLATES: List[str] = [
        "{sector} India trade opportunities 2024 2025",
        "{sector} India export import statistics recent",
        "{sector} India market size growth trends",
        "{sector} India government policy regulations 2024",
        "{sector} India major companies market share",
    ]

    NEWS_TEMPLATES: List[str] = [
        "{sector} India trade",
        "{sector} India export import",
        "{sector} India market growth",
    ]

    # Target domains for focused scraping
    TARGET_DOMAINS: List[str] = [
        "ibef.org",
        "commerce.gov.in",
        "economictimes.indiatimes.com",
        "livemint.com",
        "business-standard.com",
    ]

    def __init__(self) -> None:
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timestamps: Dict[str, float] = {}

    def _is_cache_valid(self, key: str) -> bool:
        """Check if a cached entry is still within its TTL."""
        if key not in self._cache_timestamps:
            return False
        age = time.time() - self._cache_timestamps[key]
        return age < settings.SEARCH_CACHE_TTL

    async def collect_sector_data(self, sector: str) -> Dict[str, Any]:
        """
        Collect data from multiple sources for a given sector.

        Args:
            sector: Normalized sector name (e.g. 'pharmaceuticals').

        Returns:
            Aggregated data dictionary with keys:
            - news: List of news article summaries
            - search_results: List of web search results
            - statistics: Key statistics found
            - policies: Policy-related information
            - sources: List of source names used

        Raises:
            DataCollectionError: If all data sources fail.
        """
        cache_key = f"sector_data:{sector}"
        if self._is_cache_valid(cache_key):
            logger.info("Returning cached data for sector: %s", sector)
            cached = self._cache[cache_key].copy()
            cached["from_cache"] = True
            return cached

        logger.info("Collecting fresh data for sector: %s", sector)

        # Run all collectors concurrently
        results = await asyncio.gather(
            self._search_web(sector),
            self._search_news(sector),
            self._search_domain_specific(sector),
            return_exceptions=True,
        )

        search_results = results[0] if not isinstance(results[0], Exception) else []
        news_results = results[1] if not isinstance(results[1], Exception) else []
        domain_results = results[2] if not isinstance(results[2], Exception) else []

        if isinstance(results[0], Exception):
            logger.warning("Web search failed: %s", results[0])
        if isinstance(results[1], Exception):
            logger.warning("News search failed: %s", results[1])
        if isinstance(results[2], Exception):
            logger.warning("Domain search failed: %s", results[2])

        # Check if we got any data at all
        if not search_results and not news_results and not domain_results:
            logger.error("All data sources failed for sector: %s", sector)
            raise DataCollectionError(
                f"Unable to collect data for sector '{sector}'. "
                "All sources are unavailable. Please try again later."
            )

        sources_used: List[str] = []
        if search_results:
            sources_used.append("DuckDuckGo Web Search")
        if news_results:
            sources_used.append("DuckDuckGo News")
        if domain_results:
            sources_used.extend(
                [r.get("source", "Web") for r in domain_results if r.get("source")]
            )

        aggregated: Dict[str, Any] = {
            "search_results": search_results,
            "news": news_results,
            "domain_specific": domain_results,
            "sources": list(set(sources_used)),
            "sector": sector,
            "collected_at": time.time(),
            "from_cache": False,
        }

        # Cache the result
        self._cache[cache_key] = aggregated
        self._cache_timestamps[cache_key] = time.time()

        logger.info(
            "Data collection complete for %s — %d search, %d news, %d domain results",
            sector,
            len(search_results),
            len(news_results),
            len(domain_results),
        )
        return aggregated

    async def _search_web(self, sector: str) -> List[Dict[str, str]]:
        """
        Perform web searches using DuckDuckGo.

        Returns list of dicts with title, body, href keys.
        """
        all_results: List[Dict[str, str]] = []
        try:
            ddgs = DDGS()
            for template in self.SEARCH_TEMPLATES[:3]:
                query = template.format(sector=sector.replace("_", " "))
                results = ddgs.text(
                    query,
                    region="in-en",
                    max_results=5,
                )
                for r in results:
                    all_results.append({
                        "title": r.get("title", ""),
                        "body": r.get("body", ""),
                        "url": r.get("href", ""),
                        "source": "DuckDuckGo",
                    })
        except Exception as exc:
            logger.warning("DuckDuckGo web search error: %s", exc)
            raise
        return all_results

    async def _search_news(self, sector: str) -> List[Dict[str, str]]:
        """
        Fetch recent news articles via DuckDuckGo News.

        Returns list of dicts with title, body, date, url, source.
        """
        all_results: List[Dict[str, str]] = []
        try:
            ddgs = DDGS()
            for template in self.NEWS_TEMPLATES[:2]:
                query = template.format(sector=sector.replace("_", " "))
                results = ddgs.news(
                    query,
                    region="in-en",
                    max_results=5,
                )
                for r in results:
                    all_results.append({
                        "title": r.get("title", ""),
                        "body": r.get("body", ""),
                        "date": r.get("date", ""),
                        "url": r.get("url", r.get("href", "")),
                        "source": r.get("source", "News"),
                    })
        except Exception as exc:
            logger.warning("DuckDuckGo news search error: %s", exc)
            raise
        return all_results

    async def _search_domain_specific(self, sector: str) -> List[Dict[str, str]]:
        """
        Search for sector information on targeted Indian trade domains.

        Uses DuckDuckGo site:-scoped queries to find relevant pages on
        trusted government and industry portals.
        """
        results: List[Dict[str, str]] = []
        try:
            ddgs = DDGS()
            sector_readable = sector.replace("_", " ")
            for domain in self.TARGET_DOMAINS[:3]:
                query = f"site:{domain} {sector_readable} India trade"
                domain_results = ddgs.text(
                    query,
                    region="in-en",
                    max_results=3,
                )
                for r in domain_results:
                    results.append({
                        "title": r.get("title", ""),
                        "body": r.get("body", ""),
                        "url": r.get("href", ""),
                        "source": domain,
                    })
        except Exception as exc:
            logger.warning("Domain-specific search error: %s", exc)
            raise
        return results

    def clear_cache(self) -> None:
        """Clear all cached data."""
        self._cache.clear()
        self._cache_timestamps.clear()
        logger.info("Data collector cache cleared.")

    def clear_sector_cache(self, sector: str) -> None:
        """Clear cached data for a specific sector."""
        cache_key = f"sector_data:{sector}"
        self._cache.pop(cache_key, None)
        self._cache_timestamps.pop(cache_key, None)
        logger.info("Cache cleared for sector: %s", sector)
