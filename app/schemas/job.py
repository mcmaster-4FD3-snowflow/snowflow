from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.location import Location


class JobStatus(str, Enum):
    PENDING = "PENDING"
    DISPATCHED = "DISPATCHED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class JobTrigger(str, Enum):
    SNOWFALL_THRESHOLD = "SNOWFALL_THRESHOLD"
    MANUAL = "MANUAL"


class Job(BaseModel):
    id: UUID
    location_id: UUID
    status: JobStatus = JobStatus.PENDING
    triggered_by: JobTrigger = JobTrigger.SNOWFALL_THRESHOLD
    trigger_depth_cm: float | None = None
    created_at: datetime


class JobWithLocation(Job):
    location: Location


class AssignedJob(JobWithLocation):
    # The route and driver currently responsible for the job; None if it isn't on an active route.
    route_id: UUID | None = None
    driver_id: UUID | None = None


class JobCreate(BaseModel):
    # Jobs a manager creates are always MANUAL; SNOWFALL_THRESHOLD jobs come only from the weather monitor.
    location_id: UUID


class JobImportRequest(BaseModel):
    """One job or many: send a list of one for a single job."""

    jobs: list[JobCreate] = Field(min_length=1, max_length=500)

class JobUpdate(BaseModel):
    customer_phone: str = Field(min_length=1, examples=["905-555-0142"])