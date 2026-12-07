"""
API routes for lead capture and health checks.

Endpoints:
- POST /api/leads: Accept diagnostic form submissions (HTMX or JSON)
- GET /health: Health check endpoint for monitoring
"""

import logging
from typing import Annotated, Union

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse

from app.config import get_settings
from app.schemas.lead import (
    ErrorResponse,
    LeadCreate,
    LeadRead,
    LeadResponse,
    ValidationErrorDetail,
)
from app.services.supabase_client import get_supabase_service
from app.services.whatsapp import build_whatsapp_url

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["api"])


# ──────────────────────────────────────────────────────────────
# Dependency: Supabase Service
# ──────────────────────────────────────────────────────────────

async def get_db_service():
    """Dependency to get SupabaseService instance."""
    return get_supabase_service()


# ──────────────────────────────────────────────────────────────
# POST /api/leads - Diagnostic Form Submission
# ──────────────────────────────────────────────────────────────

@router.post(
    "/leads",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"model": LeadResponse, "description": "Lead created successfully"},
        400: {"model": ErrorResponse, "description": "Validation error"},
        422: {"model": ErrorResponse, "description": "Unprocessable entity"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
        503: {"model": ErrorResponse, "description": "Service unavailable (Supabase unreachable)"},
    },
    summary="Crear lead desde formulario de diagnóstico",
    description="""
    Acepta envíos del formulario "Diagnóstico Rápido" vía HTMX o JSON.
    Valida todos los campos con Pydantic, inserta en Supabase y devuelve
    una confirmación HTML (para HTMX) o JSON con un enlace wa.me prellenado.
    """,
)
async def create_lead(
    request: Request,
    lead_data: LeadCreate,
    db_service=Depends(get_db_service),
) -> Union[LeadResponse, HTMLResponse]:
    """
    Create a new lead from diagnostic form submission.

    Supports both:
    - JSON requests (Content-Type: application/json)
    - Form/HTMX requests (Content-Type: application/x-www-form-urlencoded)

    Returns:
    - JSON response for API clients
    - HTML partial for HTMX (hx-target swap)
    """
    # Determine response format based on Accept header or HTMX
    is_htmx = request.headers.get("HX-Request") == "true"
    accept_json = "application/json" in request.headers.get("Accept", "")

    try:
        # Convert to database format and insert
        db_data = lead_data.to_db_dict()
        inserted_lead = await db_service.insert_lead(db_data)

        # Build WhatsApp URL with submitted data for immediate contact
        whatsapp_url = build_whatsapp_url(
            "diagnostico_submit",
            business_name=lead_data.business_name,
            municipality=Municipality.labels().get(lead_data.municipality, lead_data.municipality),
            revenue_bracket=RevenueBracket.labels().get(lead_data.revenue_bracket, lead_data.revenue_bracket),
            pain_point=PainPoint.labels().get(lead_data.pain_point, lead_data.pain_point),
            whatsapp_phone=lead_data.whatsapp_phone,
        )

        # Create response object
        lead_read = LeadRead(**inserted_lead)
        response = LeadResponse(
            lead_id=lead_read.id,
            whatsapp_url=whatsapp_url,
            whatsapp_message_preview=(
                f"Hola, acabo de completar el Diagnóstico Rápido. "
                f"Mi negocio: {lead_data.business_name} ({lead_data.municipality}). "
                f"Quiero que me contacten."
            ),
        )

        # Return HTML partial for HTMX, JSON for API clients
        if is_htmx or not accept_json:
            return _render_confirmation_html(response, lead_data)

        return response

    except HTTPException:
        raise
    except ValueError as e:
        # Validation errors from Supabase service
        logger.warning(f"Lead validation error: {e}")
        return _handle_validation_error(str(e), is_htmx)
    except RuntimeError as e:
        # Supabase connection/insertion errors
        logger.error(f"Lead insertion failed: {e}")
        return _handle_service_error(str(e), is_htmx)
    except Exception as e:
        # Unexpected errors
        logger.exception(f"Unexpected error creating lead: {e}")
        return _handle_unexpected_error(is_htmx)


# ──────────────────────────────────────────────────────────────
# GET /health - Health Check
# ──────────────────────────────────────────────────────────────

@router.get(
    "/health",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    summary="Health check",
    description="Endpoint de salud para monitoreo y load balancers. Verifica conectividad con Supabase.",
)
async def health_check(db_service=Depends(get_db_service)) -> dict:
    """
    Health check endpoint.

    Returns:
        JSON with status and database connectivity info.
    """
    settings = get_settings()

    # Check database connectivity
    db_healthy = await db_service.health_check()

    response = {
        "status": "healthy" if db_healthy else "degraded",
        "service": "altiq-api",
        "version": "1.0.0",
        "environment": settings.app_env,
        "database": "connected" if db_healthy else "disconnected",
    }

    status_code = status.HTTP_200_OK if db_healthy else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(content=response, status_code=status_code)


# ──────────────────────────────────────────────────────────────
# Helper Functions for Response Rendering
# ──────────────────────────────────────────────────────────────

def _render_confirmation_html(response: LeadResponse, lead_data: LeadCreate) -> HTMLResponse:
    """
    Render HTML confirmation partial for HTMX swap.

    This replaces the form with a success message and WhatsApp button.
    """
    html = f"""
    <div id="form-result" class="mt-6 p-6 bg-green-50 border border-green-200 rounded-xl animate-fade-in">
        <div class="flex items-center gap-3 text-green-800 mb-4">
            <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
            </svg>
            <h3 class="text-lg font-semibold">¡Diagnóstico completado!</h3>
        </div>

        <p class="text-green-700 mb-4">
            Gracias <strong>{lead_data.business_name}</strong>. Hemos recibido tu información y te contactaremos pronto.
        </p>

        <div class="bg-white rounded-lg p-4 border border-green-100 mb-4">
            <p class="text-sm text-green-600 mb-2">Tu mensaje prellenado para WhatsApp:</p>
            <p class="text-sm text-green-800 font-mono bg-green-50 p-2 rounded">{response.whatsapp_message_preview}</p>
        </div>

        <a
            href="{response.whatsapp_url}"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-2 w-full sm:w-auto px-6 py-3 bg-green-600 text-white font-medium rounded-lg hover:bg-green-700 transition-colors focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-2"
            data-cta-context="diagnostico_submit"
        >
            <svg class="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.472.099-.174.05-.372-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.372-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378 9.86 9.86 0 01-1.378-5.031h-.004A9.87 9.87 0 013 12c0-5.42 4.42-9.84 9.875-9.84 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.898 6.994c0 5.42-4.42 9.875-9.875 9.875z"/>
            </svg>
            Abrir WhatsApp y enviar
        </a>

        <p class="mt-3 text-sm text-green-600 text-center">
            O espera nuestra llamada/email en las próximas 24 horas.
        </p>
    </div>
    """
    return HTMLResponse(content=html, status_code=201)


def _handle_validation_error(message: str, is_htmx: bool) -> Union[HTMLResponse, JSONResponse]:
    """Handle validation errors with appropriate response format."""
    error_response = ErrorResponse(
        error="validation_error",
        message=message,
        details=[ValidationErrorDetail(field="form", message=message)],
    )

    if is_htmx:
        html = f"""
        <div id="form-result" class="mt-6 p-6 bg-red-50 border border-red-200 rounded-xl animate-fade-in">
            <div class="flex items-center gap-3 text-red-800 mb-4">
                <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                </svg>
                <h3 class="text-lg font-semibold">Error en el formulario</h3>
            </div>
            <p class="text-red-700">{message}</p>
            <button
                type="button"
                onclick="this.closest('#form-result').remove()"
                class="mt-4 text-sm text-red-600 hover:underline"
            >
                Cerrar e intentar de nuevo
            </button>
        </div>
        """
        return HTMLResponse(content=html, status_code=400)

    return JSONResponse(content=error_response.model_dump(), status_code=400)


def _handle_service_error(message: str, is_htmx: bool) -> Union[HTMLResponse, JSONResponse]:
    """Handle service/database errors with appropriate response format."""
    error_response = ErrorResponse(
        error="service_unavailable",
        message="No pudimos guardar tu información en este momento. Por favor, inténtalo de nuevo en unos minutos o contáctanos directamente por WhatsApp.",
    )

    if is_htmx:
        html = f"""
        <div id="form-result" class="mt-6 p-6 bg-yellow-50 border border-yellow-200 rounded-xl animate-fade-in">
            <div class="flex items-center gap-3 text-yellow-800 mb-4">
                <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"></path>
                </svg>
                <h3 class="text-lg font-semibold">Servicio temporalmente no disponible</h3>
            </div>
            <p class="text-yellow-700 mb-4">
                No pudimos procesar tu solicitud en este momento.
            </p>
            <a
                href="{build_whatsapp_url('sticky')}"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex items-center gap-2 px-6 py-3 bg-yellow-600 text-white font-medium rounded-lg hover:bg-yellow-700 transition-colors"
            >
                <svg class="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.472.099-.174.05-.372-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.372-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378 9.86 9.86 0 01-1.378-5.031h-.004A9.87 9.87 0 013 12c0-5.42 4.42-9.84 9.875-9.84 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.898 6.994c0 5.42-4.42 9.875-9.875 9.875z"/>
                </svg>
                Contactar por WhatsApp directamente
            </a>
        </div>
        """
        return HTMLResponse(content=html, status_code=503)

    return JSONResponse(content=error_response.model_dump(), status_code=503)


def _handle_unexpected_error(is_htmx: bool) -> Union[HTMLResponse, JSONResponse]:
    """Handle unexpected errors with appropriate response format."""
    error_response = ErrorResponse(
        error="internal_error",
        message="Ocurrió un error inesperado. Nuestro equipo ha sido notificado. Por favor, inténtalo de nuevo o contáctanos por WhatsApp.",
    )

    if is_htmx:
        html = f"""
        <div id="form-result" class="mt-6 p-6 bg-red-50 border border-red-200 rounded-xl animate-fade-in">
            <div class="flex items-center gap-3 text-red-800 mb-4">
                <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                </svg>
                <h3 class="text-lg font-semibold">Error inesperado</h3>
            </div>
            <p class="text-red-700">{error_response.message}</p>
        </div>
        """
        return HTMLResponse(content=html, status_code=500)

    return JSONResponse(content=error_response.model_dump(), status_code=500)


# ──────────────────────────────────────────────────────────────
# Import enums for label lookups (avoid circular imports)
# ──────────────────────────────────────────────────────────────

from app.schemas.lead import Municipality, RevenueBracket, PainPoint