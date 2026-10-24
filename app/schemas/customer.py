from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class Customer(BaseModel):
    id: UUID
    manager_id: UUID | None = None
    company_name: str
    contact_name: str | None = None
    email: str | None = None
    phone: str
    created_at: datetime


class CustomerCreate(BaseModel):
    company_name: str = Field(min_length=1)
    contact_name: str | None = None
    email: str | None = None
    phone: str = Field(min_length=1)
