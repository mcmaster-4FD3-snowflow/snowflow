from fastapi import HTTPException
from supabase import Client

from app.schemas.job import AssignedJob, JobImportRequest, JobStatus, JobTrigger, JobWithLocation, JobUpdate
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


def get_assigned_jobs_by_manager_id(db: Client, manager_id: str) -> list[AssignedJob]:
    # A dispatched job can also have stops on routes cancelled by a re-dispatch; only its stop on an
    # ACTIVE route says who is doing it now. Jobs without one still come back, with no driver or route.
    jobs_res = (
        db.table("Job")
        .select("*, Location!inner(*), Route_Stop(Route!inner(id, driver_id, status))")
        .eq("Location.manager_id", manager_id)
        .eq("status", JobStatus.DISPATCHED.value)
        .eq("Route_Stop.Route.status", RouteStatus.ACTIVE.value)
        .execute()
    )
    jobs = []
    for row in jobs_res.data:
        route = next((stop["Route"] for stop in row.get("Route_Stop") or [] if stop.get("Route")), None)
        jobs.append(AssignedJob.model_validate({
            **row,
            "location": row["Location"],
            "route_id": route["id"] if route else None,
            "driver_id": route["driver_id"] if route else None,
        }))
    return jobs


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


def create_jobs(db: Client, payload: JobImportRequest, manager_id: str) -> list[JobWithLocation]:
    # Every job must be at one of this manager's locations; reject the whole batch otherwise.
    location_ids = {str(job.location_id) for job in payload.jobs}
    owned_res = (
        db.table("Location")
        .select("id")
        .in_("id", list(location_ids))
        .eq("manager_id", manager_id)
        .execute()
    )
    unknown = location_ids - {row["id"] for row in owned_res.data}
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Locations not found for this manager: {', '.join(sorted(unknown))}",
        )

    # A single insert is one statement, so the batch goes in all together or not at all.
    rows = [
        {"location_id": str(job.location_id), "status": JobStatus.PENDING.value, "triggered_by": JobTrigger.MANUAL.value}
        for job in payload.jobs
    ]
    inserted_res = db.table("Job").insert(rows).execute()

    jobs_res = (
        db.table("Job")
        .select("*, Location!inner(*)")
        .in_("id", [row["id"] for row in inserted_res.data])
        .execute()
    )
    return [_to_job_with_location(row) for row in jobs_res.data]

def update_job_info(db: Client, payload: JobUpdate, id: str):
    location_res = (
          db.table("Location")
                  .select("*, Job!inner(id), Customer!inner(id)")
                  .eq("Job.id", id)
                  .execute()
        )

    customer_id = location_res.data[0].get("Customer").get("id")          
      
    if payload.customer_phone is not None:
        jobs_update_res = (
            db.table("Customer")
            .update({"phone_number":payload.customer_phone})
            .eq("id", customer_id)
            .execute()
        ) 

        return "Update Successful"

    return "Nothing updated"

    