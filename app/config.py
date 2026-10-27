from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List

class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_KEY: str
    SUPABASE_JWT: str
    GOOGLE_MAPS_API_KEY: str
    CORS_ORIGINS: List[str]
    STOP_PHOTO_BUCKET: str = "stop-photos"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()