from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List

class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_KEY: str
    SUPABASE_JWT: str
    GOOGLE_MAPS_API_KEY: str
    CORS_ORIGINS: List[str]
    STOP_PHOTO_BUCKET: str = "stop-photos"
    # Azure Notification Hubs; push is skipped while these are unset.
    NOTIFICATION_HUB_NAMESPACE: str | None = None
    NOTIFICATION_HUB_NAME: str | None = None
    NOTIFICATION_HUB_KEY: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()