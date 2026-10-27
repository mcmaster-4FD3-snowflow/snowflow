from uuid import UUID
from datetime import datetime
from pydantic import BaseModel


class ReportIssueRequest(BaseModel):
    job_id: UUID
    reason: str
    additional_details: str



class Issue(BaseModel):
    id: UUID
    creator_id: UUID
    job_id: UUID
    created_at: datetime
    status: str | None = None
    reason: str | None = None
    additional_details: str | None = None


class ReportIssuenResponse(BaseModel):
    status: str = "FAILED"
    message: str
