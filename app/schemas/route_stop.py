from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class StopStatus(str, Enum):
    PENDING = "PENDING"
    EN_ROUTE = "EN_ROUTE"
    IN_PROGRESS = "IN_PROGRESS"
    CLEARED = "CLEARED"
    SKIPPED = "SKIPPED"


class RouteStop(BaseModel):
    id: UUID
    route_id: UUID
    job_id: UUID
    sequence_order: int = Field(ge=1)
    status: StopStatus = StopStatus.PENDING
    arrived_at: datetime | None = None
    completed_at: datetime | None = None
    photo_url: str | None = None


class RouteStopWithLocation(RouteStop):
    # Where the stop is, flattened from its job's location.
    name: str
    address: str
    latitude: float
    longitude: float
    priority: int
