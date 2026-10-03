from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel


class UserRole(str, Enum):
    DRIVER = "driver"
    MANAGER = "manager"


class Profile(BaseModel):
    id: UUID
    email: str
    first_name: str | None = None
    last_name: str | None = None
    role: UserRole = UserRole.DRIVER
    created_at: datetime
    updated_at: datetime
