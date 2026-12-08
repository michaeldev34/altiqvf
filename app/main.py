"""
FastAPI application factory and main entry point.

Configures:
- FastAPI app with lifespan management
- CORS middleware
- Static files mounting
- Jinja2 templates with custom filters
- Route registration
- Exception handlers
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.routes import api, web
from app.services.supabase_client import supabase_lifespan
from app.services.whatsapp import whatsapp_href

# ──────────────────────────────────────────────────────────────
# Logging Configuration
# ──────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Reduce noise from third-party loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("supabase").setLevel(logging.WARNING)


# ──────────────────────────────────────────────────────────────
# Application Lifespan
# ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    Handles startup and shutdown events:
    - Initialize Supabase client
    - Cleanup on shutdown
    """
    settings = get_settings()

    # DEBUG: Log validated settings (post-stripping) to verify they're loaded correctly
    logger.info(f"DEBUG SUPABASE_URL: {settings.supabase_url}")
    key_preview = settings.supabase_key[:12] + "..." if len(settings.supabase_key) > 12 else "***"
    logger.info(f"DEBUG SUPABASE_KEY prefix: {key_preview}")
    logger.info(f"DEBUG APP_ENV: {settings.app_env}")
    logger.info(f"DEBUG AGENCY_WHATSAPP_NUMBER: {settings.agency_whatsapp_number}")

    # Startup
    logger.info(f"Starting AltIQ API in {settings.app_env} mode")
    async with supabase_lifespan():
        yield
    # Shutdown
    logger.info("Shutting down AltIQ API")


# ──────────────────────────────────────────────────────────────
# FastAPI App Factory
# ──────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.

    Returns:
        Configured FastAPI instance.
    """
    settings = get_settings()

    app = FastAPI(
        title="AltIQ API",
        description="Backend para landing page de automatización administrativa y facturación CFDI 4.0",
        version="1.0.0",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        lifespan=lifespan,
    )

    # ──────────────────────────────────────────────────────────
    # CORS Middleware
    # ──────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    # ──────────────────────────────────────────────────────────
    # Static Files
    # ──────────────────────────────────────────────────────────
    static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")
        logger.info(f"Mounted static files from {static_dir}")
    else:
        logger.warning(f"Static directory not found: {static_dir}")

    # ──────────────────────────────────────────────────────────
    # Jinja2 Templates
    # ──────────────────────────────────────────────────────────
    templates_dir = Path(__file__).parent / "templates"
    global templates
    templates = Jinja2Templates(directory=templates_dir)

    # Register custom Jinja2 filters
    templates.env.filters["whatsapp_href"] = whatsapp_href

    # Spanish date filter for templates
    def date_es_filter(value: str) -> str:
        """Format current date in Spanish (e.g., '15 de diciembre de 2024')."""
        if value == "today":
            now = datetime.now()
            months_es = [
                "enero", "febrero", "marzo", "abril", "mayo", "junio",
                "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
            ]
            return f"{now.day} de {months_es[now.month - 1]} de {now.year}"
        return value

    templates.env.filters["whatsapp_href"] = whatsapp_href
    templates.env.filters["date_es"] = date_es_filter

    # Add global template variables
    templates.env.globals["settings"] = settings

    logger.info(f"Configured Jinja2 templates from {templates_dir}")

    # ──────────────────────────────────────────────────────────
    # Exception Handlers
    # ──────────────────────────────────────────────────────────

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        """Handle HTTP exceptions with HTML or JSON response."""
        if request.headers.get("HX-Request") == "true" or "text/html" in request.headers.get("Accept", ""):
            # Return HTML error page for HTMX or browser requests
            return templates.TemplateResponse(
                f"errors/{exc.status_code}.html",
                {"request": request, "error": exc.detail, "status_code": exc.status_code},
                status_code=exc.status_code,
            )
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "error": "http_error", "message": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Handle Pydantic validation errors."""
        errors = []
        for error in exc.errors():
            field = " -> ".join(str(loc) for loc in error["loc"])
            errors.append({
                "field": field,
                "message": error["msg"],
                "type": error["type"],
            })

        logger.warning(f"Validation error: {errors}")

        if request.headers.get("HX-Request") == "true":
            # Return HTML error for HTMX
            html = f"""
            <div id="form-result" class="mt-6 p-6 bg-red-50 border border-red-200 rounded-xl animate-fade-in">
                <div class="flex items-center gap-3 text-red-800 mb-4">
                    <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                    <h3 class="text-lg font-semibold">Error de validación</h3>
                </div>
                <ul class="text-red-700 space-y-1">
                    {''.join(f'<li>• {e["field"]}: {e["message"]}</li>' for e in errors)}
                </ul>
                <button
                    type="button"
                    onclick="this.closest('#form-result').remove()"
                    class="mt-4 text-sm text-red-600 hover:underline"
                >
                    Cerrar e intentar de nuevo
                </button>
            </div>
            """
            return HTMLResponse(content=html, status_code=422)

        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error": "validation_error",
                "message": "Datos de entrada inválidos",
                "details": errors,
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """Handle unexpected exceptions."""
        logger.exception(f"Unhandled exception: {exc}")

        if request.headers.get("HX-Request") == "true" or "text/html" in request.headers.get("Accept", ""):
            return templates.TemplateResponse(
                "errors/500.html",
                {"request": request, "error": "Error interno del servidor"},
                status_code=500,
            )

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "internal_error",
                "message": "Ocurrió un error inesperado. Nuestro equipo ha sido notificado.",
            },
        )

    # ──────────────────────────────────────────────────────────
    # Route Registration
    # ──────────────────────────────────────────────────────────
    app.include_router(web.router)
    app.include_router(api.router)

    # ──────────────────────────────────────────────────────────
    # Root Redirect (optional)
    # ──────────────────────────────────────────────────────────
    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        """Serve favicon."""
        from fastapi.responses import FileResponse
        favicon_path = static_dir / "images" / "favicon.ico"
        if favicon_path.exists():
            return FileResponse(favicon_path)
        return JSONResponse(status_code=404, content={"error": "Not found"})

    return app


# ──────────────────────────────────────────────────────────────
# Application Instance
# ──────────────────────────────────────────────────────────────

app = create_app()

# Export templates for use in routes
templates: Jinja2Templates


# ──────────────────────────────────────────────────────────────
# Main Entry Point (for direct execution)
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )