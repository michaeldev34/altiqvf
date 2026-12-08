"""
Application configuration using Pydantic Settings.

Loads environment variables from .env file and provides type-safe access
to configuration values throughout the application.
"""

from functools import lru_cache
from typing import List, Optional, Union

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    All settings can be overridden via environment variables or .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ──────────────────────────────────────────────────────────────
    # Supabase Configuration
    # ──────────────────────────────────────────────────────────────
    supabase_url: str = Field(
        ...,
        description="Supabase project URL (e.g., https://xxx.supabase.co)",
        validation_alias="SUPABASE_URL",
    )
    supabase_key: str = Field(
        ...,
        description="Supabase anon or service role key",
        validation_alias="SUPABASE_KEY",
    )

    # ──────────────────────────────────────────────────────────────
    # WhatsApp Configuration
    # ──────────────────────────────────────────────────────────────
    agency_whatsapp_number: str = Field(
        ...,
        description="Agency WhatsApp number (10 digits, Mexico LADA + number, NO country code 52, NO +, NO spaces/dashes)",
        validation_alias="AGENCY_WHATSAPP_NUMBER",
        min_length=10,
        max_length=10,
        pattern=r"^\d{10}$",
    )

    # ──────────────────────────────────────────────────────────────
    # Application Settings
    # ──────────────────────────────────────────────────────────────
    app_env: str = Field(
        default="development",
        description="Application environment: development, staging, production",
        validation_alias="APP_ENV",
    )
    debug: bool = Field(
        default=True,
        description="Enable debug mode",
        validation_alias="DEBUG",
    )
    log_level: str = Field(
        default="INFO",
        description="Logging level: DEBUG, INFO, WARNING, ERROR",
        validation_alias="LOG_LEVEL",
    )

    # ──────────────────────────────────────────────────────────────
    # Security & Rate Limiting
    # ──────────────────────────────────────────────────────────────
    rate_limit_rpm: int = Field(
        default=60,
        description="Rate limit: requests per minute per IP",
        validation_alias="RATE_LIMIT_RPM",
        ge=1,
        le=1000,
    )
    allowed_origins: List[str] = Field(
        default=["http://localhost:8000", "http://127.0.0.1:8000"],
        description="Allowed CORS origins",
        validation_alias="ALLOWED_ORIGINS",
    )

    # ──────────────────────────────────────────────────────────────
    # Validators
    # ──────────────────────────────────────────────────────────────
    @field_validator("supabase_url", "supabase_key", mode="before")
    @classmethod
    def strip_whitespace_and_quotes(cls, v: str) -> str:
        """Strip whitespace, newlines, and surrounding quotes from Supabase credentials."""
        if isinstance(v, str):
            # Strip whitespace, \r, \n, then surrounding single/double quotes
            return v.strip().strip('"').strip("'")
        return v

    @field_validator("supabase_url")
    @classmethod
    def validate_supabase_url(cls, v: str) -> str:
        """Ensure Supabase URL has proper format."""
        if not v.startswith("https://") or not v.endswith(".supabase.co"):
            raise ValueError("SUPABASE_URL must be a valid Supabase project URL (https://xxx.supabase.co)")
        return v.rstrip("/")

    @field_validator("agency_whatsapp_number")
    @classmethod
    def validate_whatsapp_number(cls, v: str) -> str:
        """Ensure WhatsApp number is exactly 10 digits."""
        if not v.isdigit() or len(v) != 10:
            raise ValueError("AGENCY_WHATSAPP_NUMBER must be exactly 10 digits (LADA + number, no country code)")
        return v

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Parse comma-separated origins string into list."""
        if isinstance(v, str):
            # Try to parse as JSON first (for complex values), then fall back to comma-separated
            try:
                import json
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                pass
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    # ──────────────────────────────────────────────────────────────
    # Computed Properties
    # ──────────────────────────────────────────────────────────────
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.app_env.lower() == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_env.lower() == "production"

    @property
    def whatsapp_country_code(self) -> str:
        """WhatsApp country code for Mexico."""
        return "52"

    @property
    def whatsapp_full_number(self) -> str:
        """Full WhatsApp number with country code (e.g., 528331234567)."""
        return f"{self.whatsapp_country_code}{self.agency_whatsapp_number}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Get cached settings instance.

    Uses lru_cache to ensure Settings is only instantiated once per process.
    This is the recommended pattern for Pydantic Settings in FastAPI applications.
    """
    return Settings()


# Convenience instance for direct import
settings = get_settings()