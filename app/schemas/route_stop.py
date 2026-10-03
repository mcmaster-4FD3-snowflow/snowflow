from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class StopStatus(str, Enum):
    PENDING = "PENDING"
    EN_ROUTE = "EN_ROUTE"
    CLEARED = "CLEARED"
    SKIPPED = "SKIPPED"


class RouteStop(BaseModel):
    id: UUID
    route_id: UUID
    job_id: UUID
    sequence_order: int = Field(ge=1)
    status: StopStatus = StopStatus.PENDING
    photo_url: str | None = None
    arrived_at: datetime | None = None
    completed_at: datetime | None = None


class ClearStopRequest(BaseModel):
    photo_url: str | None = None


class ClearStopResponse(BaseModel):
    stop_id: UUID
    job_id: UUID
    status: StopStatus
    completed_at: datetime
