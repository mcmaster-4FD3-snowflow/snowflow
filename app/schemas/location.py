from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class Location(BaseModel):
    id: UUID
    customer_id: UUID
    manager_id: UUID | None = None
    name: str
    address: str
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    priority: int = Field(default=1, ge=1, le=3)
    created_at: datetime
