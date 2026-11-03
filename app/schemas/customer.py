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
    company_name: str = Field(min_length=1, examples=["Westdale Plaza Inc."])
    contact_name: str | None = Field(default=None, examples=["Maria Chen"])
    email: str | None = Field(default=None, examples=["maria.chen@westdaleplaza.ca"])
    phone: str = Field(min_length=1, examples=["905-555-0142"])
