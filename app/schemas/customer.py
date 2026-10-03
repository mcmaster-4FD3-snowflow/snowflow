from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Customer(BaseModel):
    id: UUID
    company_name: str
    contact_name: str | None = None
    email: str | None = None
    phone: str
    created_at: datetime
