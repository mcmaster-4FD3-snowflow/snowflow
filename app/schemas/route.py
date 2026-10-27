from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.route_stop import StopStatus


class RouteStatus(str, Enum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Route(BaseModel):
    id: UUID
    driver_id: UUID
    status: RouteStatus = RouteStatus.ACTIVE
    total_duration_sec: int = Field(ge=0)
    start_latitude: float = Field(ge=-90.0, le=90.0)
    start_longitude: float = Field(ge=-180.0, le=180.0)
    overview_polyline: str | None = None
    dispatched_at: datetime
    completed_at: datetime | None = None


class ActiveRouteStop(BaseModel):
    stop_id: UUID
    job_id: UUID
    sequence_order: int
    status: StopStatus
    name: str
    address: str
    latitude: float
    longitude: float
    priority: int
    photo_url: str | None = None


class ActiveRouteResponse(BaseModel):
    route_id: UUID
    total_duration_sec: int
    depot_latitude: float
    depot_longitude: float
    overview_polyline: str
    stops: list[ActiveRouteStop]
