from supabase import Client

from app.schemas.job import JobStatus, JobWithLocation
from app.schemas.route import RouteStatus


def _to_job_with_location(row: dict) -> JobWithLocation:
    return JobWithLocation.model_validate({**row, "location": row["Location"]})


def get_jobs_by_manager_id(db: Client, manager_id: str, status: JobStatus | None = None) -> list[JobWithLocation]:
    # A job belongs to the manager who owns its location.
    query = (
        db.table("Job")
        .select("*, Location!inner(*)")
        .eq("Location.manager_id", manager_id)
    )
    if status is not None:
        query = query.eq("status", status.value)
    return [_to_job_with_location(row) for row in query.execute().data]


def get_jobs_by_driver_id(db: Client, driver_id: str) -> list[JobWithLocation]:
    # A job is assigned to a driver through a stop on one of their routes; cancelled routes were replaced by a re-dispatch.
    jobs_res = (
        db.table("Job")
        .select("*, Location!inner(*), Route_Stop!inner(Route!inner(driver_id, status))")
        .eq("Route_Stop.Route.driver_id", driver_id)
        .neq("Route_Stop.Route.status", RouteStatus.CANCELLED.value)
        .order("created_at", desc=True)
        .execute()
    )
    return [_to_job_with_location(row) for row in jobs_res.data]

