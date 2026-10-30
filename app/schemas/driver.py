from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Driver(BaseModel):
    id: UUID
    first_name: str | None = None
    last_name: str | None = None
    phone_number: str
    truck_identifier: str
    is_active: bool = True
    created_at: datetime

class UpdateDriverRequest(BaseModel):
    phone_number: str
    truck_identifier: str
    email: str

class UpdateDriverResponse(BaseModel):
    driver_id: UUID
    message: str
    status: str = "FAILED"
