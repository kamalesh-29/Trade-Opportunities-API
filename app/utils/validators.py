"""
Input validation utilities for the Trade Opportunities API.

Centralizes sector name validation and sanitization logic.
"""

from typing import Set

# ── Supported Sectors ────────────────────────────────────────────────────────
ALLOWED_SECTORS: Set[str] = {
    "pharmaceuticals",
    "technology",
    "agriculture",
    "manufacturing",
    "automotive",
    "textiles",
    "fmcg",
    "banking",
    "renewable_energy",
    "retail",
    "chemicals",
    "infrastructure",
    "telecom",
    "healthcare",
    "defense",
    "electronics",
    "food_processing",
    "logistics",
    "real_estate",
    "education",
}

# Human-readable display names
SECTOR_DISPLAY_NAMES: dict[str, str] = {
    "pharmaceuticals": "Pharmaceuticals",
    "technology": "Technology & IT",
    "agriculture": "Agriculture",
    "manufacturing": "Manufacturing",
    "automotive": "Automotive",
    "textiles": "Textiles & Apparel",
    "fmcg": "Fast-Moving Consumer Goods (FMCG)",
    "banking": "Banking & Financial Services",
    "renewable_energy": "Renewable Energy",
    "retail": "Retail",
    "chemicals": "Chemicals & Petrochemicals",
    "infrastructure": "Infrastructure",
    "telecom": "Telecommunications",
    "healthcare": "Healthcare",
    "defense": "Defense & Aerospace",
    "electronics": "Electronics",
    "food_processing": "Food Processing",
    "logistics": "Logistics & Supply Chain",
    "real_estate": "Real Estate",
    "education": "Education & EdTech",
}


def normalize_sector(sector: str) -> str:
    """
    Normalize a sector name to its canonical form.

    Args:
        sector: Raw sector string from the user.

    Returns:
        Lowercased, stripped, whitespace-replaced sector name.
    """
    return sector.lower().strip().replace(" ", "_").replace("-", "_")


def validate_sector(sector: str) -> tuple[bool, str]:
    """
    Validate that a sector name is in the allowed set.

    Args:
        sector: Raw sector string.

    Returns:
        Tuple of (is_valid, normalized_name_or_error_message).
    """
    normalized = normalize_sector(sector)
    if normalized in ALLOWED_SECTORS:
        return True, normalized
    return False, (
        f"Invalid sector '{sector}'. Supported sectors: "
        f"{', '.join(sorted(ALLOWED_SECTORS))}"
    )


def get_display_name(sector: str) -> str:
    """Return the human-readable display name for a sector."""
    normalized = normalize_sector(sector)
    return SECTOR_DISPLAY_NAMES.get(normalized, normalized.replace("_", " ").title())
