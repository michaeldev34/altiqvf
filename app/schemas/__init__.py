"""
Schemas package - Pydantic models for validation and serialization.
"""

from app.schemas.lead import (
    ErrorResponse,
    LeadCreate,
    LeadRead,
    LeadResponse,
    Municipality,
    PainPoint,
    RevenueBracket,
    ValidationErrorDetail,
    sanitize_text,
    validate_business_name,
    validate_mexican_phone,
)

__all__ = [
    "ErrorResponse",
    "LeadCreate",
    "LeadRead",
    "LeadResponse",
    "Municipality",
    "PainPoint",
    "RevenueBracket",
    "ValidationErrorDetail",
    "sanitize_text",
    "validate_business_name",
    "validate_mexican_phone",
]