"""
WhatsApp deep-link builder for Mexican numbers.

Zero-dependency, pure stdlib. No paid WhatsApp Business API required.
Generates URLs following the https://wa.me/<number>?text=<url_encoded_text> specification.
"""

import re
from urllib.parse import quote_plus
from typing import Dict

from app.config import get_settings

# ──────────────────────────────────────────────────────────────
# Message Templates by CTA Context
# ──────────────────────────────────────────────────────────────

# All messages in Mexican Spanish, respectful tone, no technical jargon
MESSAGE_TEMPLATES: Dict[str, str] = {
    # Hero Primary CTA on landing page
    "hero": (
        "Hola, me interesa un diagnóstico gratuito para automatizar la administración "
        "y facturación de mi negocio en la zona Tampico–Madero–Altamira. "
        "¿Podemos platicar unos minutos?"
    ),
    # Solution 1: Facturación Rápida CFDI 4.0
    "saas_basico": (
        "Hola, me interesa el paquete **Esencial** (facturación CFDI 4.0 + control de clientes). "
        "Mi negocio factura menos de $500k al año. ¿Es adecuado para mí?"
    ),
    # Solution 2: Control Administrativo sin Caos (Dashboard de ventas/inventarios)
    "saas_profesional": (
        "Hola, me interesa el paquete **Profesional** (con inventario y reportes). "
        "Necesito controlar stock y ventas. ¿Me pueden dar más detalles?"
    ),
    # Solution 3: Automatización con IA Práctica (Recordatorios de cobro y cortes diarios por WhatsApp)
    "saas_empresa": (
        "Hola, me interesa el paquete **Empresa** (API, soporte prioritario, SLA). "
        "Tenemos operación grande y requerimos integración. ¿Agendamos una llamada?"
    ),
    # Custom Web Development & Consulting CTA
    "web_a_medida": (
        "Hola, necesito **desarrollo de software a la medida** para mi negocio. "
        "Tenemos un proceso específico que Excel ya no resuelve. ¿Cómo empezamos?"
    ),
    # Consultoría de procesos
    "consultoria_procesos": (
        "Hola, busco **consultoría para ordenar mis procesos** antes de automatizar. "
        "Queremos salir de hojas de cálculo y tener control real. ¿Nos platicamos?"
    ),
    # Sticky/floating button on all pages
    "sticky": (
        "Hola, estoy navegando su sitio y quiero preguntar por sus servicios. "
        "Mi negocio está en la zona conurbada. ¿Me pueden orientar?"
    ),
    # Diagnostic form submission confirmation
    "diagnostico_submit": (
        "Hola, acabo de completar el **Diagnóstico Rápido** en su sitio. "
        "Mi negocio: {business_name} ({municipality}). "
        "Facturación: {revenue_bracket}. Dolor principal: {pain_point}. "
        "Mi WhatsApp: {whatsapp_phone}. "
        "Quiero que me contacten para ver opciones. Gracias."
    ),
}

# ──────────────────────────────────────────────────────────────
# Phone Number Normalization
# ──────────────────────────────────────────────────────────────

_DIGITS_ONLY = re.compile(r"\D")


def normalize_mexican_phone(raw: str) -> str:
    """
    Convert any phone input to 10 digits (LADA + number) without country code.

    Accepts formats like:
    - "833 123 4567"
    - "+52 833 123 4567"
    - "528331234567"
    - "833-123-4567"

    Args:
        raw: Raw phone number string.

    Returns:
        Normalized 10-digit string.

    Raises:
        ValueError: If the input doesn't resolve to exactly 10 digits.
    """
    digits = _DIGITS_ONLY.sub("", raw)

    # Remove leading 52 (Mexico country code) if present with 12 digits total
    if digits.startswith("52") and len(digits) == 12:
        digits = digits[2:]

    if len(digits) != 10:
        raise ValueError(
            f"Teléfono inválido: se esperan 10 dígitos (LADA + número), "
            f"se recibieron {len(digits)} dígitos: {digits!r}"
        )

    return digits


# ──────────────────────────────────────────────────────────────
# URL Builder
# ──────────────────────────────────────────────────────────────

def build_wa_link(phone: str, message: str) -> str:
    """
    Build a WhatsApp deep link URL.

    Strictly follows the https://wa.me/<number>?text=<url_encoded_text> specification.
    Number must be in international format: country code (52) + 10-digit number,
    no '+', no leading zeros, no spaces/dashes.

    Args:
        phone: 10-digit Mexican phone number (LADA + number, no country code).
        message: Pre-filled message text.

    Returns:
        Complete wa.me URL ready for use in href attributes.

    Raises:
        ValueError: If phone is not exactly 10 digits.
    """
    # Validate phone is 10 digits
    if not phone.isdigit() or len(phone) != 10:
        raise ValueError(f"Phone must be 10 digits, got: {phone!r}")

    settings = get_settings()
    full_number = f"{settings.whatsapp_country_code}{phone}"
    encoded_message = quote_plus(message, encoding="utf-8")

    return f"https://wa.me/{full_number}?text={encoded_message}"


def build_whatsapp_url(cta_context: str, **template_vars: str) -> str:
    """
    Generate a WhatsApp URL using a predefined message template.

    Args:
        cta_context: Key in MESSAGE_TEMPLATES (e.g., "hero", "saas_profesional", "diagnostico_submit").
        **template_vars: Variables for formatting the template (used for diagnostico_submit).

    Returns:
        Complete wa.me URL with pre-filled message.

    Raises:
        KeyError: If cta_context is not a valid template key.
        ValueError: If template formatting fails due to missing variables.
    """
    template = MESSAGE_TEMPLATES.get(cta_context)
    if not template:
        available = ", ".join(sorted(MESSAGE_TEMPLATES.keys()))
        raise KeyError(
            f"Contexto CTA desconocido: {cta_context!r}. "
            f"Disponibles: {available}"
        )

    try:
        message = template.format(**template_vars) if template_vars else template
    except KeyError as e:
        raise ValueError(f"Variable faltante en plantilla {cta_context!r}: {e}") from e

    settings = get_settings()
    return build_wa_link(settings.agency_whatsapp_number, message)


# ──────────────────────────────────────────────────────────────
# Jinja2 Template Filter
# ──────────────────────────────────────────────────────────────

def whatsapp_href(cta_context: str, **vars: str) -> str:
    """
    Jinja2 filter to generate WhatsApp URLs in templates.

    Usage in template:
        <a href="{{ 'hero' | whatsapp_href }}">Hablar por WhatsApp</a>
        <a href="{{ 'diagnostico_submit' | whatsapp_href(business_name='Mi Negocio', ...) }}">Confirmar</a>

    Args:
        cta_context: Template key from MESSAGE_TEMPLATES.
        **vars: Template variables for formatting.

    Returns:
        Complete wa.me URL.
    """
    return build_whatsapp_url(cta_context, **vars)


# ──────────────────────────────────────────────────────────────
# Utility: Get All Available Contexts
# ──────────────────────────────────────────────────────────────

def get_available_contexts() -> Dict[str, str]:
    """
    Get all available CTA contexts with their template messages.

    Useful for debugging or admin interfaces.

    Returns:
        Dictionary mapping context keys to template messages.
    """
    return MESSAGE_TEMPLATES.copy()