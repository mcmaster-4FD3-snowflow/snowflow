from fastapi import APIRouter, Depends, HTTPException
from supabase import Client
from app.jwt_auth import get_current_manager
from app.schemas.current_user import CurrentUser
from postgrest.exceptions import APIError

from app.deps import get_db
from app.schemas.driver import Driver
from app.schemas.route import Route
from app.schemas.manager import Manager
from app.schemas.job import Job
from app.schemas.job import JobStatus

router = APIRouter(tags=["manager"])

@router.get("/manager", response_model=Manager)
def get_manager(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        manager_res = db.table("Manager").select("*").eq("id", str(user.sub)).execute()
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


    if not manager_res.data:
        raise HTTPException(status_code=404, detail="Manager not found for this user")

    return Manager.model_validate(manager_res.data[0])

@router.get("/manager/routes", response_model=list[Route])
def get_manager_routes(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        routes_res = db.table("Route").select("*, Driver!inner(manager_id)").eq("Driver.manager_id", str(user.sub)).execute()

        return [Route.model_validate(row) for row in routes_res.data]
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")

    
def _manager_jobs(db: Client, manager_id: str, status: JobStatus | None = None) -> list[Job]:
    # A job belongs to the manager who owns its location.
    query = (
        db.table("Job")
        .select("*, Location!inner(location_id)")
        .eq("Location.manager_id", manager_id)
    )
    if status is not None:
        query = query.eq("status", status.value)
    return [Job.model_validate(row) for row in query.execute().data]

@router.get("/jobs", response_model=list[Job])
def get_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return _manager_jobs(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


@router.get("/jobs/assigned", response_model=list[Job])
def get_assigned_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return _manager_jobs(db, str(user.sub), JobStatus.DISPATCHED)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


@router.get("/jobs/unassigned", response_model=list[Job])
def get_unassigned_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return _manager_jobs(db, str(user.sub), JobStatus.PENDING)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


@router.get("/jobs/completed", response_model=list[Job])
def get_completed_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return _manager_jobs(db, str(user.sub), JobStatus.COMPLETED)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


@router.get("/manager/drivers", response_model=list[Driver])
def get_manager_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        drivers_res = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", str(user.sub)).execute()
        return [Driver.model_validate(row) for row in drivers_res.data]

    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


@router.get("/manager/drivers/active", response_model=list[Driver])
def get_active_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        drivers_res = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", str(user.sub)).eq("is_active", True).execute()
        return [Driver.model_validate(row) for row in drivers_res.data]
    
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")

@router.get("/manager/drivers/inactive", response_model=list[Driver])
def get_inactive_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        drivers_res = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", str(user.sub)).eq("is_active", False).execute()
        return [Driver.model_validate(row) for row in drivers_res.data]

    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")




   

