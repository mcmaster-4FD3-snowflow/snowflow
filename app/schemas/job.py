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


class JobCreate(BaseModel):
    location_id: UUID
    triggered_by: JobTrigger = JobTrigger.MANUAL
    trigger_depth_cm: float | None = Field(default=None, ge=0)


class JobImportRequest(BaseModel):
    """One job or many: send a list of one for a single job."""

    jobs: list[JobCreate] = Field(min_length=1, max_length=500)
