from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Manager(BaseModel):
    id: UUID
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None
    department: str | None = None
    created_at: datetime
