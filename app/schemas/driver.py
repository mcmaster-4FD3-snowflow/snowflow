from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Driver(BaseModel):
    id: UUID
    first_name: str | None = None
    last_name: str | None = None
    phone_number: str
    email: str | None = None
    truck_identifier: str
    is_active: bool = True
    created_at: datetime

class UpdateDriverRequest(BaseModel):
    phone_number: str | None = None
    truck_identifier: str | None = None
    email: str | None = None

class UpdateDriverResponse(BaseModel):
    driver_id: UUID
    message: str
    status: str = "FAILED"
