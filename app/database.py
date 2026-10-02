from supabase import create_client, Client
from app.config import settings

supabase: Client = create_client(
    supabase_url=settings.SUPABASE_URL,
    supabase_key=settings.SUPABASE_KEY
)


def get_db() -> Client:
    return supabase