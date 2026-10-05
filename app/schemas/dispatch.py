from uuid import UUID

from pydantic import BaseModel, Field


class DispatchRunRequest(BaseModel):
    depot_latitude: float = Field(ge=-90.0, le=90.0)
    depot_longitude: float = Field(ge=-180.0, le=180.0)


class DispatchRouteSummary(BaseModel):
    route_id: UUID
    driver_id: UUID
    stop_count: int
    total_duration_sec: int
    overview_polyline: str


class DispatchRunResponse(BaseModel):
    status: str = "SUCCESS"
    routes_generated: int
    routes: list[DispatchRouteSummary]
