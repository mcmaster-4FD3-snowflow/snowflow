from supabase import Client

from app.schemas.job import Job, JobStatus


def get_jobs_by_manager_id(db: Client, manager_id: str, status: JobStatus | None = None) -> list[Job]:
    # A job belongs to the manager who owns its location.
    query = (
        db.table("Job")
        .select("*, Location!inner(manager_id)")
        .eq("Location.manager_id", manager_id)
    )
    if status is not None:
        query = query.eq("status", status.value)
    return [Job.model_validate(row) for row in query.execute().data]
