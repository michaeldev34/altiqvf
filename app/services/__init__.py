"""
Services package - Business logic and external integrations.
"""

from app.services.supabase_client import (
    SupabaseService,
    get_supabase_client,
    get_supabase_service,
    supabase_lifespan,
)
from app.services.whatsapp import (
    MESSAGE_TEMPLATES,
    build_wa_link,
    build_whatsapp_url,
    get_available_contexts,
    normalize_mexican_phone,
    whatsapp_href,
)

__all__ = [
    # Supabase
    "SupabaseService",
    "get_supabase_client",
    "get_supabase_service",
    "supabase_lifespan",
    # WhatsApp
    "MESSAGE_TEMPLATES",
    "build_wa_link",
    "build_whatsapp_url",
    "get_available_contexts",
    "normalize_mexican_phone",
    "whatsapp_href",
]