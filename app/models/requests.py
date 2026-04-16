"""
Pydantic request models for the Trade Opportunities API.
"""

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    """Request body for user registration."""

    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Unique username for the account.",
        examples=["market_analyst"],
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=128,
        description="Account password (min 6 characters).",
        examples=["secureP@ss123"],
    )


class LoginRequest(BaseModel):
    """Request body for user login."""

    username: str = Field(..., description="Registered username.")
    password: str = Field(..., description="Account password.")
