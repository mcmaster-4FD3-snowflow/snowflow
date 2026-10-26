from uuid import UUID
from datetime import datetime
from pydantic import BaseModel


class ReportIssueRequest(BaseModel):
    job_id: UUID
    reason: str
    additional_details: str



class Issue(BaseModel):
    id: UUID
    created_by: UUID
    job_id: UUID
    created_at: datetime
    status: str
    reason: str
    additional_details: str


class ReportIssuenResponse(BaseModel):
    status: str = "FAILED"
    message: str
