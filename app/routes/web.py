"""
Web routes for server-rendered pages.

Endpoints:
- GET /: Landing page with hero, services, diagnostic form, and WhatsApp CTAs
"""

import logging
from typing import Annotated, List, Dict, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.services.supabase_client import get_supabase_service
from app.services.whatsapp import build_whatsapp_url, MESSAGE_TEMPLATES

logger = logging.getLogger(__name__)

router = APIRouter(tags=["web"])


# ──────────────────────────────────────────────────────────────
# Dependency: Templates
# ──────────────────────────────────────────────────────────────

def get_templates() -> Jinja2Templates:
    """Get Jinja2Templates instance."""
    # This will be overridden in main.py with the actual templates instance
    from app.main import templates
    return templates


# ──────────────────────────────────────────────────────────────
# GET / - Landing Page
# ──────────────────────────────────────────────────────────────

@router.get(
    "/",
    response_class=HTMLResponse,
    summary="Página de inicio",
    description="Landing page mobile-first con hero, servicios, formulario de diagnóstico y CTAs de WhatsApp.",
)
async def home(
    request: Request,
    templates: Annotated[Jinja2Templates, Depends(get_templates)],
    db_service=Depends(get_supabase_service),
) -> HTMLResponse:
    """
    Render the mobile-first landing page.

    Injects:
    - Pre-built wa.me links for all CTA contexts
    - Dynamic service packages from Supabase
    - Municipality, revenue bracket, and pain point enums for form selects
    """
    settings = get_settings()

    # Fetch active service packages from database
    packages = await db_service.get_active_packages()

    # Group packages by category for template rendering
    saas_packages = [p for p in packages if p.get("category") == "saas_administracion"]
    consulting_packages = [p for p in packages if p.get("category") == "web_consulting"]

    # Build all WhatsApp URLs for template injection
    wa_links = {
        "hero": build_whatsapp_url("hero"),
        "sticky": build_whatsapp_url("sticky"),
        "floating": build_whatsapp_url("sticky"),  # alias for floating CTA
        "saas_basico": build_whatsapp_url("saas_basico"),
        "saas_profesional": build_whatsapp_url("saas_profesional"),
        "saas_empresa": build_whatsapp_url("saas_empresa"),
        "web_a_medida": build_whatsapp_url("web_a_medida"),
        "consultoria_procesos": build_whatsapp_url("consultoria_procesos"),
    }

    # Form select options (from enums)
    from app.schemas.lead import Municipality, RevenueBracket, PainPoint

    context = {
        "request": request,
        "settings": settings,
        "wa_links": wa_links,
        "saas_packages": saas_packages,
        "consulting_packages": consulting_packages,
        "municipalities": Municipality.values(),
        "municipality_labels": Municipality.labels(),
        "revenue_brackets": RevenueBracket.values(),
        "revenue_bracket_labels": RevenueBracket.labels(),
        "pain_points": PainPoint.values(),
        "pain_point_labels": PainPoint.labels(),
        # SEO / Meta
        "page_title": "AltIQ — Automatización administrativa y facturación CFDI 4.0 para PyMEs en Tampico, Madero, Altamira",
        "page_description": "Diagnóstico gratuito para automatizar tu administración, facturación CFDI 4.0 e inventarios. Software a la medida y consultoría para negocios en la zona conurbada.",
        "page_keywords": "facturación CFDI 4.0, automatización administrativa, software a la medida, consultoría procesos, PyMEs Tampico, Madero, Altamira",
        # JSON-LD structured data
        "json_ld": _build_json_ld(settings),
    }

    return templates.TemplateResponse("index.html", context)


# ──────────────────────────────────────────────────────────────
# Helper: JSON-LD Structured Data
# ──────────────────────────────────────────────────────────────

def _build_json_ld(settings) -> Dict[str, Any]:
    """Build JSON-LD structured data for SEO."""
    return {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": "AltIQ",
        "description": "Automatización administrativa, facturación CFDI 4.0 y desarrollo de software a la medida para PyMEs en Tampico, Ciudad Madero y Altamira.",
        "url": "https://altiq.mx",
        "telephone": f"+52 {settings.agency_whatsapp_number[:3]} {settings.agency_whatsapp_number[3:6]} {settings.agency_whatsapp_number[6:]}",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": "Tampico",
            "addressRegion": "Tamaulipas",
            "addressCountry": "MX",
        },
        "geo": {
            "@type": "GeoCoordinates",
            "latitude": "22.2553",
            "longitude": "-97.8686",
        },
        "areaServed": [
            {"@type": "City", "name": "Tampico"},
            {"@type": "City", "name": "Ciudad Madero"},
            {"@type": "City", "name": "Altamira"},
        ],
        "priceRange": "$$$",
        "currenciesAccepted": "MXN",
        "paymentAccepted": "Transferencia, Efectivo, Tarjeta",
        "openingHoursSpecification": [
            {
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "opens": "09:00",
                "closes": "18:00",
            }
        ],
        "sameAs": [
            "https://wa.me/52" + settings.agency_whatsapp_number,
        ],
    }


# ──────────────────────────────────────────────────────────────
# Additional Page Routes (placeholders for future expansion)
# ──────────────────────────────────────────────────────────────

@router.get("/servicios", response_class=HTMLResponse, include_in_schema=False)
async def servicios(
    request: Request,
    templates: Annotated[Jinja2Templates, Depends(get_templates)],
    db_service=Depends(get_supabase_service),
) -> HTMLResponse:
    """Página de servicios detallada."""
    packages = await db_service.get_active_packages()
    saas_packages = [p for p in packages if p.get("category") == "saas_administracion"]
    consulting_packages = [p for p in packages if p.get("category") == "web_consulting"]

    from app.services.whatsapp import build_whatsapp_url

    wa_links = {
        "sticky": build_whatsapp_url("sticky"),
        "saas_basico": build_whatsapp_url("saas_basico"),
        "saas_profesional": build_whatsapp_url("saas_profesional"),
        "saas_empresa": build_whatsapp_url("saas_empresa"),
        "web_a_medida": build_whatsapp_url("web_a_medida"),
        "consultoria_procesos": build_whatsapp_url("consultoria_procesos"),
    }

    context = {
        "request": request,
        "saas_packages": saas_packages,
        "consulting_packages": consulting_packages,
        "wa_links": wa_links,
        "page_title": "Servicios — AltIQ",
        "page_description": "Conoce nuestros paquetes de facturación CFDI 4.0, control administrativo, desarrollo a la medida y consultoría.",
    }
    return templates.TemplateResponse("pages/servicios.html", context)


@router.get("/diagnostico", response_class=HTMLResponse, include_in_schema=False)
async def diagnostico(
    request: Request,
    templates: Annotated[Jinja2Templates, Depends(get_templates)],
) -> HTMLResponse:
    """Página dedicada al diagnóstico rápido."""
    from app.services.whatsapp import build_whatsapp_url
    from app.schemas.lead import Municipality, RevenueBracket, PainPoint

    wa_links = {
        "sticky": build_whatsapp_url("sticky"),
        "hero": build_whatsapp_url("hero"),
    }

    context = {
        "request": request,
        "wa_links": wa_links,
        "municipalities": Municipality.values(),
        "municipality_labels": Municipality.labels(),
        "revenue_brackets": RevenueBracket.values(),
        "revenue_bracket_labels": RevenueBracket.labels(),
        "pain_points": PainPoint.values(),
        "pain_point_labels": PainPoint.labels(),
        "page_title": "Diagnóstico Rápido — AltIQ",
        "page_description": "Completa nuestro diagnóstico gratuito en 2 minutos y recibe recomendaciones personalizadas para tu negocio.",
    }
    return templates.TemplateResponse("pages/diagnostico.html", context)


@router.get("/nosotros", response_class=HTMLResponse, include_in_schema=False)
async def nosotros(
    request: Request,
    templates: Annotated[Jinja2Templates, Depends(get_templates)],
) -> HTMLResponse:
    """Página nosotros."""
    from app.services.whatsapp import build_whatsapp_url

    wa_links = {
        "sticky": build_whatsapp_url("sticky"),
        "hero": build_whatsapp_url("hero"),
    }

    context = {
        "request": request,
        "wa_links": wa_links,
        "page_title": "Nosotros — AltIQ",
        "page_description": "Conoce al equipo detrás de AltIQ: expertos en automatización, facturación y desarrollo de software para PyMEs.",
    }
    return templates.TemplateResponse("pages/nosotros.html", context)


@router.get("/contacto", response_class=HTMLResponse, include_in_schema=False)
async def contacto(
    request: Request,
    templates: Annotated[Jinja2Templates, Depends(get_templates)],
) -> HTMLResponse:
    """Página de contacto."""
    from app.services.whatsapp import build_whatsapp_url

    wa_links = {
        "sticky": build_whatsapp_url("sticky"),
        "hero": build_whatsapp_url("hero"),
    }

    context = {
        "request": request,
        "wa_links": wa_links,
        "page_title": "Contacto — AltIQ",
        "page_description": "Contáctanos por WhatsApp, email o formulario. Estamos en Tampico, Madero y Altamira.",
    }
    return templates.TemplateResponse("pages/contacto.html", context)