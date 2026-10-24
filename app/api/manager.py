"""Manager endpoints: /manager, /manager/routes, /manager/drivers/*, /manager/jobs/*, /manager/dispatch/run"""

from fastapi import APIRouter, Depends, HTTPException, status
from supabase import Client

from app.deps import get_db
from app.jwt_auth import get_current_manager
from app.schemas.current_user import CurrentUser
from app.schemas.dispatch import DispatchRunRequest, DispatchRunResponse
from app.schemas.driver import Driver
from app.schemas.job import JobStatus, JobWithLocation
from app.schemas.manager import Manager
from app.schemas.route import Route
from app.services.dispatch import run_dispatch
from app.services.drivers import get_drivers_by_manager_id
from app.services.jobs import get_jobs_by_manager_id
from app.services.managers import get_manager_by_id
from app.services.routes import get_routes_by_manager_id

router = APIRouter(prefix="/manager", tags=["manager"])

@router.get("", response_model=Manager)
def get_manager(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        manager = get_manager_by_id(db, str(user.sub))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

    if manager is None:
        raise HTTPException(status_code=404, detail="Manager not found for this user")

    return manager

@router.get("/routes", response_model=list[Route])
def get_manager_routes(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_routes_by_manager_id(db, str(user.sub))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs", response_model=list[JobWithLocation])
def get_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs/assigned", response_model=list[JobWithLocation])
def get_assigned_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub), JobStatus.DISPATCHED)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs/unassigned", response_model=list[JobWithLocation])
def get_unassigned_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub), JobStatus.PENDING)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs/completed", response_model=list[JobWithLocation])
def get_completed_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub), JobStatus.COMPLETED)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/drivers", response_model=list[Driver])
def get_manager_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_drivers_by_manager_id(db, str(user.sub))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/drivers/active", response_model=list[Driver])
def get_active_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_drivers_by_manager_id(db, str(user.sub), is_active=True)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/drivers/inactive", response_model=list[Driver])
def get_inactive_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_drivers_by_manager_id(db, str(user.sub), is_active=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.post("/dispatch/run", response_model=DispatchRunResponse, status_code=status.HTTP_201_CREATED)
def run_optimization_and_dispatch(
    payload: DispatchRunRequest,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    return run_dispatch(db, payload, str(user.sub))
