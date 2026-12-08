"""
Supabase client singleton and typed query helpers.

Provides a centralized, lazily-initialized Supabase client with
typed methods for common database operations.
"""

import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from supabase import Client, create_client
from supabase._sync.client import SupabaseException

from app.config import get_settings

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────
# Module-level singleton
# ──────────────────────────────────────────────────────────────

_supabase_client: Optional[Client] = None
_supabase_client_failed: bool = False


def get_supabase_client() -> Optional[Client]:
    """
    Get or create the Supabase client singleton.

    Returns:
        Initialized Supabase client, or None if initialization failed (dev mode).

    Raises:
        RuntimeError: If client initialization fails and not in development mode.
    """
    global _supabase_client, _supabase_client_failed

    if _supabase_client is not None:
        return _supabase_client

    if _supabase_client_failed:
        return None

    settings = get_settings()

    # ──────────────────────────────────────────────────────────
    # Safe startup diagnostics (no secret leakage)
    # ──────────────────────────────────────────────────────────
    raw_url = settings.supabase_url
    raw_key = settings.supabase_key

    # Log diagnostics
    key_len = len(raw_key)
    key_prefix = raw_key[:12] if key_len >= 12 else raw_key
    url_host = raw_url.replace("https://", "").split(".")[0] if raw_url else "unset"

    logger.info(f"Supabase init: url_host={url_host}, key_len={key_len}, key_prefix={key_prefix}")

    try:
        _supabase_client = create_client(settings.supabase_url, settings.supabase_key)
        logger.info("Supabase client initialized successfully")
        return _supabase_client

    except SupabaseException as e:
        # Catch Supabase-specific errors (Invalid API key, etc.)
        err_msg = str(e)
        logger.error(f"SupabaseException during client init: {err_msg}")

        # Actionable guidance for common failures
        if "Invalid API key" in err_msg or "invalid key" in err_msg.lower():
            logger.error(
                "ACTION REQUIRED: 'Invalid API key' — likely causes:\n"
                "  1. supabase-py version < 2.15.0 (run: pip install 'supabase>=2.15.0,<3.0.0')\n"
                "  2. SUPABASE_KEY has trailing whitespace/quotes (fixed by config validator)\n"
                "  3. Key belongs to a different Supabase project than SUPABASE_URL\n"
                "  4. Key was rotated/revoked in Supabase dashboard\n"
                "  5. Using anon key where service_role required (or vice versa)"
            )
        elif "Invalid URL" in err_msg or "invalid url" in err_msg.lower():
            logger.error(
                "ACTION REQUIRED: 'Invalid URL' — check SUPABASE_URL format "
                "(must be https://<project-ref>.supabase.co)"
            )

        _supabase_client_failed = True
        if settings.is_development:
            logger.warning("Running in development mode without Supabase connection")
            return None
        raise RuntimeError(f"Supabase client initialization failed: {err_msg}") from e

    except Exception as e:
        # Fallback for unexpected errors
        logger.exception(f"Unexpected error initializing Supabase client: {e}")
        _supabase_client_failed = True
        if settings.is_development:
            logger.warning("Running in development mode without Supabase connection")
            return None
        raise RuntimeError(f"Supabase client initialization failed: {e}") from e


def reset_supabase_client() -> None:
    """Reset the singleton (useful for testing)."""
    global _supabase_client, _supabase_client_failed
    _supabase_client = None
    _supabase_client_failed = False


# ──────────────────────────────────────────────────────────────
# Typed Query Helpers
# ──────────────────────────────────────────────────────────────

class SupabaseService:
    """
    High-level service layer for Supabase operations.

    Encapsulates all database queries with proper error handling
    and type-safe return values.
    """

    def __init__(self, client: Optional[Client] = None):
        self._client = client or get_supabase_client()

    @property
    def client(self) -> Optional[Client]:
        return self._client

    def _check_client(self) -> bool:
        """Check if client is available."""
        if self._client is None:
            logger.warning("Supabase client not available (development mode)")
            return False
        return True

    # ──────────────────────────────────────────────────────────
    # Leads Operations
    # ──────────────────────────────────────────────────────────

    async def insert_lead(self, lead_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Insert a new lead into the database.

        Args:
            lead_data: Dictionary with lead fields matching the leads table schema.

        Returns:
            The inserted lead record with generated UUID and timestamp.

        Raises:
            RuntimeError: If insertion fails or client not available.
        """
        if not self._check_client():
            raise RuntimeError("Supabase client not available (development mode)")

        try:
            response = self._client.table("leads").insert(lead_data).execute()

            if not response.data:
                raise RuntimeError("Lead insertion returned no data")

            logger.info(f"Lead inserted successfully: {response.data[0].get('id')}")
            return response.data[0]

        except Exception as e:
            logger.error(f"Failed to insert lead: {e}")
            raise RuntimeError(f"Lead insertion failed: {e}") from e

    async def get_lead_by_id(self, lead_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a lead by its UUID.

        Args:
            lead_id: UUID of the lead.

        Returns:
            Lead record if found, None otherwise.
        """
        try:
            response = self._client.table("leads").select("*").eq("id", lead_id).single().execute()
            return response.data
        except Exception as e:
            logger.error(f"Failed to get lead {lead_id}: {e}")
            return None

    async def list_leads(
        self,
        limit: int = 50,
        offset: int = 0,
        municipality: Optional[str] = None,
        pain_point: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        List leads with optional filters.

        Args:
            limit: Maximum number of records to return.
            offset: Number of records to skip.
            municipality: Filter by municipality.
            pain_point: Filter by pain point.

        Returns:
            List of lead records ordered by created_at DESC.
        """
        try:
            query = self._client.table("leads").select("*").order("created_at", desc=True).range(offset, offset + limit - 1)

            if municipality:
                query = query.eq("municipality", municipality)
            if pain_point:
                query = query.eq("pain_point", pain_point)

            response = query.execute()
            return response.data or []

        except Exception as e:
            logger.error(f"Failed to list leads: {e}")
            return []

    # ──────────────────────────────────────────────────────────
    # Service Packages Operations
    # ──────────────────────────────────────────────────────────

    async def get_active_packages(self) -> List[Dict[str, Any]]:
        """
        Get all active service packages ordered by category and sort_order.

        Returns:
            List of active service package records.
        """
        if not self._check_client():
            return []

        try:
            response = (
                self._client.table("service_packages")
                .select("*")
                .eq("is_active", True)
                .order("category")
                .order("sort_order")
                .execute()
            )
            return response.data or []
        except Exception as e:
            logger.error(f"Failed to get active packages: {e}")
            return []

    async def get_package_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        """
        Get a service package by its slug.

        Args:
            slug: Package slug (e.g., 'saas-basico').

        Returns:
            Package record if found and active, None otherwise.
        """
        try:
            response = (
                self._client.table("service_packages")
                .select("*")
                .eq("slug", slug)
                .eq("is_active", True)
                .single()
                .execute()
            )
            return response.data
        except Exception as e:
            logger.error(f"Failed to get package {slug}: {e}")
            return None

    async def get_packages_by_category(self, category: str) -> List[Dict[str, Any]]:
        """
        Get active packages filtered by category.

        Args:
            category: Package category ('saas_administracion' or 'web_consulting').

        Returns:
            List of package records in the category.
        """
        try:
            response = (
                self._client.table("service_packages")
                .select("*")
                .eq("category", category)
                .eq("is_active", True)
                .order("sort_order")
                .execute()
            )
            return response.data or []
        except Exception as e:
            logger.error(f"Failed to get packages for category {category}: {e}")
            return []

    # ──────────────────────────────────────────────────────────
    # Health Check
    # ──────────────────────────────────────────────────────────

    async def health_check(self) -> bool:
        """
        Check database connectivity.

        Returns:
            True if database is reachable, False otherwise.
        """
        if not self._check_client():
            return False

        try:
            # Simple query to verify connection
            self._client.table("leads").select("id").limit(1).execute()
            return True
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


# ──────────────────────────────────────────────────────────────
# Dependency Injection Helper
# ──────────────────────────────────────────────────────────────

_supabase_service: Optional[SupabaseService] = None


def get_supabase_service() -> SupabaseService:
    """Get or create the SupabaseService singleton."""
    global _supabase_service
    if _supabase_service is None:
        _supabase_service = SupabaseService()
    return _supabase_service


@asynccontextmanager
async def supabase_lifespan():
    """
    Async context manager for application lifespan.

    Ensures proper initialization and cleanup of Supabase client.
    Fails fast in production with actionable error messages.
    """
    # Startup
    client = get_supabase_client()
    if client is None:
        settings = get_settings()
        if not settings.is_development:
            raise RuntimeError(
                "Supabase client unavailable in production. "
                "Check logs for 'SupabaseException' or 'Invalid API key' details."
            )
        logger.warning("Supabase client unavailable (development mode)")
    else:
        logger.info("Supabase client ready")
    try:
        yield
    finally:
        # Shutdown
        reset_supabase_client()
        logger.info("Supabase client closed")