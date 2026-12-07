"""
Pydantic schemas for lead validation and serialization.

Defines input/output models for the diagnostic form and lead management.
All models include strict validation to prevent XSS, SQL injection, and payload abuse.
"""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ──────────────────────────────────────────────────────────────
# Enums (matching Supabase enum types)
# ──────────────────────────────────────────────────────────────

class Municipality(str):
    """Municipality enum for Tampico–Madero–Altamira metro zone."""
    TAMPICO = "tampico"
    CIUDAD_MADERO = "ciudad_madero"
    ALTAMIRA = "altamira"
    OTRO = "otro"

    @classmethod
    def values(cls) -> List[str]:
        return [cls.TAMPICO, cls.CIUDAD_MADERO, cls.ALTAMIRA, cls.OTRO]

    @classmethod
    def labels(cls) -> Dict[str, str]:
        return {
            cls.TAMPICO: "Tampico",
            cls.CIUDAD_MADERO: "Ciudad Madero",
            cls.ALTAMIRA: "Altamira",
            cls.OTRO: "Otro",
        }


class RevenueBracket(str):
    """Annual revenue bracket enum (MXN)."""
    HASTA_500K = "hasta_500k"
    DE_500K_A_2M = "de_500k_a_2m"
    DE_2M_A_10M = "de_2m_a_10m"
    MAS_DE_10M = "mas_de_10m"

    @classmethod
    def values(cls) -> List[str]:
        return [cls.HASTA_500K, cls.DE_500K_A_2M, cls.DE_2M_A_10M, cls.MAS_DE_10M]

    @classmethod
    def labels(cls) -> Dict[str, str]:
        return {
            cls.HASTA_500K: "Hasta $500,000 MXN/año",
            cls.DE_500K_A_2M: "$500,001 – $2,000,000 MXN/año",
            cls.DE_2M_A_10M: "$2,000,001 – $10,000,000 MXN/año",
            cls.MAS_DE_10M: "Más de $10,000,000 MXN/año",
        }


class PainPoint(str):
    """Primary pain point enum."""
    FACTURACION_CFDI = "facturacion_cfdi"
    CONTROL_ADMINISTRATIVO = "control_administrativo"
    DESARROLLO_WEB_SOFTWARE = "desarrollo_web_software"
    CONSULTORIA = "consultoria"

    @classmethod
    def values(cls) -> List[str]:
        return [
            cls.FACTURACION_CFDI,
            cls.CONTROL_ADMINISTRATIVO,
            cls.DESARROLLO_WEB_SOFTWARE,
            cls.CONSULTORIA,
        ]

    @classmethod
    def labels(cls) -> Dict[str, str]:
        return {
            cls.FACTURACION_CFDI: "Facturación CFDI 4.0 sin multas del SAT",
            cls.CONTROL_ADMINISTRATIVO: "Control administrativo / salir de Excel",
            cls.DESARROLLO_WEB_SOFTWARE: "Desarrollo web / software a la medida",
            cls.CONSULTORIA: "Consultoría de procesos y tecnología",
        }


# ──────────────────────────────────────────────────────────────
# Validation Utilities
# ──────────────────────────────────────────────────────────────

# Regex patterns for input sanitization
_SAFE_TEXT_PATTERN = re.compile(r"^[\w\s\-\.\,\:\;\(\)\¿\?\¡\!áéíóúüñÁÉÍÓÚÜÑ]+$")
_PHONE_DIGITS_ONLY = re.compile(r"\D")
_BUSINESS_NAME_PATTERN = re.compile(r"^[\w\s\-\.\,\&\(\)\¿\?\¡\!áéíóúüñÁÉÍÓÚÜÑ]{2,100}$")


def sanitize_text(text: str, max_length: int = 500) -> str:
    """
    Sanitize text input to prevent XSS and injection attacks.

    Allows only safe characters: alphanumeric, spaces, basic punctuation,
    and Spanish accented characters.

    Args:
        text: Input text to sanitize.
        max_length: Maximum allowed length.

    Returns:
        Sanitized text.

    Raises:
        ValueError: If text contains unsafe characters or exceeds max length.
    """
    if not text or not text.strip():
        raise ValueError("El texto no puede estar vacío")

    text = text.strip()

    if len(text) > max_length:
        raise ValueError(f"El texto excede la longitud máxima de {max_length} caracteres")

    if not _SAFE_TEXT_PATTERN.match(text):
        raise ValueError("El texto contiene caracteres no permitidos")

    return text


def validate_mexican_phone(phone: str) -> str:
    """
    Validate and normalize Mexican phone number to 10 digits.

    Args:
        phone: Raw phone number string.

    Returns:
        Normalized 10-digit phone number (LADA + number).

    Raises:
        ValueError: If phone is invalid.
    """
    digits = _PHONE_DIGITS_ONLY.sub("", phone)

    # Remove leading 52 if present
    if digits.startswith("52") and len(digits) == 12:
        digits = digits[2:]

    if len(digits) != 10:
        raise ValueError(
            "El teléfono debe tener 10 dígitos (LADA + número), "
            f"se recibieron {len(digits)} dígitos"
        )

    # Validate it's a valid Mexican LADA (starts with 2-9)
    if not digits[0] in "23456789":
        raise ValueError("LADA inválida: debe comenzar con 2-9")

    return digits


def validate_business_name(name: str) -> str:
    """
    Validate business name.

    Args:
        name: Business name string.

    Returns:
        Validated and trimmed business name.

    Raises:
        ValueError: If name is invalid.
    """
    if not name or not name.strip():
        raise ValueError("El nombre del negocio es obligatorio")

    name = name.strip()

    if len(name) < 2:
        raise ValueError("El nombre del negocio debe tener al menos 2 caracteres")

    if len(name) > 100:
        raise ValueError("El nombre del negocio no puede exceder 100 caracteres")

    if not _BUSINESS_NAME_PATTERN.match(name):
        raise ValueError("El nombre del negocio contiene caracteres no permitidos")

    return name


# ──────────────────────────────────────────────────────────────
# Input Schemas (for form submission)
# ──────────────────────────────────────────────────────────────

class LeadCreate(BaseModel):
    """
    Input schema for creating a new lead from the diagnostic form.

    All fields are validated strictly to prevent injection attacks.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",  # Reject unknown fields
        validate_assignment=True,
    )

    business_name: str = Field(
        ...,
        description="Nombre del negocio",
        min_length=2,
        max_length=100,
        examples=["Tacos El Güero", "Ferretería La Economía"],
    )
    municipality: str = Field(
        ...,
        description="Municipio del negocio",
        examples=["tampico"],
    )
    revenue_bracket: str = Field(
        ...,
        description="Facturación anual estimada",
        examples=["hasta_500k"],
    )
    pain_point: str = Field(
        ...,
        description="Dolor principal del negocio",
        examples=["facturacion_cfdi"],
    )
    whatsapp_phone: str = Field(
        ...,
        description="Teléfono WhatsApp (10 dígitos, sin código de país)",
        min_length=10,
        max_length=15,
        examples=["8331234567"],
    )
    # Optional UTM parameters for attribution
    utm_source: Optional[str] = Field(
        default=None,
        description="UTM source",
        max_length=50,
        examples=["google", "facebook", "direct"],
    )
    utm_medium: Optional[str] = Field(
        default=None,
        description="UTM medium",
        max_length=50,
        examples=["cpc", "organic", "referral"],
    )
    utm_campaign: Optional[str] = Field(
        default=None,
        description="UTM campaign",
        max_length=100,
        examples=["verano_2024", "brand_awareness"],
    )
    utm_content: Optional[str] = Field(
        default=None,
        description="UTM content (which CTA triggered the lead)",
        max_length=50,
        examples=["hero", "sticky", "saas_profesional", "diagnostico_form"],
    )

    # ──────────────────────────────────────────────────────────
    # Field Validators
    # ──────────────────────────────────────────────────────────

    @field_validator("business_name")
    @classmethod
    def validate_business_name_field(cls, v: str) -> str:
        return validate_business_name(v)

    @field_validator("municipality")
    @classmethod
    def validate_municipality(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in Municipality.values():
            raise ValueError(
                f"Municipio inválido. Valores permitidos: {', '.join(Municipality.values())}"
            )
        return v

    @field_validator("revenue_bracket")
    @classmethod
    def validate_revenue_bracket(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in RevenueBracket.values():
            raise ValueError(
                f"Rango de facturación inválido. Valores permitidos: {', '.join(RevenueBracket.values())}"
            )
        return v

    @field_validator("pain_point")
    @classmethod
    def validate_pain_point(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in PainPoint.values():
            raise ValueError(
                f"Dolor principal inválido. Valores permitidos: {', '.join(PainPoint.values())}"
            )
        return v

    @field_validator("whatsapp_phone")
    @classmethod
    def validate_whatsapp_phone(cls, v: str) -> str:
        return validate_mexican_phone(v)

    @field_validator("utm_source", "utm_medium", "utm_campaign", "utm_content", mode="before")
    @classmethod
    def validate_utm_params(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        v = v.strip()
        if len(v) > 100:
            raise ValueError("Parámetro UTM demasiado largo (máx 100 caracteres)")
        # Only allow alphanumeric, dash, underscore
        if not re.match(r"^[\w\-]+$", v):
            raise ValueError("Parámetro UTM contiene caracteres no permitidos")
        return v

    # ──────────────────────────────────────────────────────────
    # Model Validator (cross-field validation)
    # ──────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "LeadCreate":
        """Additional cross-field validation if needed."""
        # Could add logic here like: if pain_point is facturacion_cfdi, revenue_bracket shouldn't be mas_de_10m without consultation
        return self

    # ──────────────────────────────────────────────────────────
    # Conversion to Database Format
    # ──────────────────────────────────────────────────────────

    def to_db_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary suitable for Supabase insertion.

        Returns:
            Dictionary with snake_case keys matching database columns.
        """
        return {
            "business_name": self.business_name,
            "municipality": self.municipality,
            "revenue_bracket": self.revenue_bracket,
            "pain_point": self.pain_point,
            "whatsapp_phone": self.whatsapp_phone,
            "utm_source": self.utm_source,
            "utm_medium": self.utm_medium,
            "utm_campaign": self.utm_campaign,
            "utm_content": self.utm_content,
        }


# ──────────────────────────────────────────────────────────────
# Output Schemas (for API responses)
# ──────────────────────────────────────────────────────────────

class LeadRead(BaseModel):
    """
    Output schema for lead records (includes database-generated fields).
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: UUID
    business_name: str
    municipality: str
    revenue_bracket: str
    pain_point: str
    whatsapp_phone: str
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    utm_content: Optional[str] = None
    created_at: datetime

    # ──────────────────────────────────────────────────────────
    # Computed Properties for Display
    # ──────────────────────────────────────────────────────────

    @property
    def municipality_label(self) -> str:
        return Municipality.labels().get(self.municipality, self.municipality)

    @property
    def revenue_bracket_label(self) -> str:
        return RevenueBracket.labels().get(self.revenue_bracket, self.revenue_bracket)

    @property
    def pain_point_label(self) -> str:
        return PainPoint.labels().get(self.pain_point, self.pain_point)


class LeadResponse(BaseModel):
    """
    Response schema for lead creation endpoint.

    Returns confirmation data and a pre-built WhatsApp deep link
    so the user can immediately contact the agency.
    """

    model_config = ConfigDict(
        populate_by_name=True,
    )

    success: bool = True
    message: str = "¡Diagnóstico completado! Te contactaremos pronto."
    lead_id: UUID
    whatsapp_url: str
    whatsapp_message_preview: str


# ──────────────────────────────────────────────────────────────
# Error Response Schema
# ──────────────────────────────────────────────────────────────

class ValidationErrorDetail(BaseModel):
    """Single validation error detail."""

    field: str
    message: str
    input_value: Optional[str] = None


class ErrorResponse(BaseModel):
    """Standard error response format."""

    success: bool = False
    error: str
    details: Optional[List[ValidationErrorDetail]] = None
    message: str = "Ocurrió un error al procesar tu solicitud. Por favor, inténtalo de nuevo."