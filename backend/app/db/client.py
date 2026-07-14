from supabase import create_client, Client
from app.core.config import settings
import logging

# Configure basic logging so we can see errors in the terminal
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_supabase_client: Client | None = None

def get_supabase_client() -> Client:
    """
    Returns a lazily-initialized Supabase client singleton.
    The client is created on first access rather than at import time,
    preventing crashes when .env credentials are missing (e.g., during tests).
    """
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
        logger.error("Supabase credentials missing in .env file.")
        raise ValueError("Missing Supabase credentials")

    _supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    return _supabase_client


class _LazyClient:
    """
    Proxy that defers Supabase client initialization until first attribute access.
    Preserves backward compatibility with existing `from app.db.client import supabase_client` usage.
    """
    def __getattr__(self, name: str):
        return getattr(get_supabase_client(), name)


# Export a single, reusable client proxy (backward-compatible module-level reference)
supabase_client = _LazyClient()
