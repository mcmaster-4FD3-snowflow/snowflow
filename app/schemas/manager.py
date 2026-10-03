from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Manager(BaseModel):
    id: UUID
    phone: str | None = None
    department: str | None = None
    created_at: datetime
