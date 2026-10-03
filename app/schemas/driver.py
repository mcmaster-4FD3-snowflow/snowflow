from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Driver(BaseModel):
    id: UUID
    phone_number: str
    truck_identifier: str
    is_active: bool = True
    created_at: datetime
