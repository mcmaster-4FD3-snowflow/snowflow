from supabase import create_client, Client
from app.config import settings

supabase: Client = create_client(
    supabase_url=settings.SUPABASE_URL,
    supabase_key=settings.SUPABASE_KEY
)


def get_db() -> Client:
    return supabase


def user_scoped_client(access_token: str) -> Client:
    client = create_client(
        supabase_url=settings.SUPABASE_URL,
        supabase_key=settings.SUPABASE_KEY,
    )
    client.postgrest.auth(access_token)
    return client