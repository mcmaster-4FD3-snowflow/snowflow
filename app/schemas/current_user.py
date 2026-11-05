from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.profile import UserRole


class CurrentUser(BaseModel):
    """Logged-in identity from the Supabase access token."""

    model_config = ConfigDict(extra="ignore")

    sub: UUID
    access_token: str = ""
    email: str | None = None
    phone: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    user_role: UserRole | None = None

    @property
    def is_driver(self) -> bool:
        return self.user_role == UserRole.DRIVER

    @property
    def is_manager(self) -> bool:
        return self.user_role == UserRole.MANAGER
