"""Manager endpoints: /manager, /manager/routes, /manager/drivers/*, /manager/jobs/*, /manager/locations, /manager/customers, /manager/devices, /manager/dispatch/run"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from supabase import Client

from app.deps import get_db
from app.jwt_auth import get_current_manager
from app.schemas.current_user import CurrentUser
from app.schemas.customer import Customer
from app.schemas.device import ManagerDeviceRegister
from app.schemas.dispatch import DispatchRunRequest, DispatchRunResponse
from app.schemas.driver import Driver
from app.schemas.job import JobImportRequest, JobStatus, JobWithLocation
from app.schemas.location import Location, LocationCreate
from app.schemas.manager import Manager
from app.schemas.route import Route
from app.services.customers import get_customers_by_manager_id
from app.services.devices import register_manager_device, unregister_device
from app.services.dispatch import run_dispatch
from app.services.drivers import get_drivers_by_manager_id
from app.services.jobs import create_jobs, get_jobs_by_manager_id
from app.services.locations import create_location, get_locations_by_manager_id
from app.services.managers import get_manager_by_id
from app.services.push import notify_driver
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

@router.post("/jobs", response_model=list[JobWithLocation], status_code=status.HTTP_201_CREATED)
def import_jobs(
    payload: JobImportRequest,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    return create_jobs(db, payload, str(user.sub))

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

@router.get("/locations", response_model=list[Location])
def get_manager_locations(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_locations_by_manager_id(db, str(user.sub))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.post("/locations", response_model=Location, status_code=status.HTTP_201_CREATED)
def add_location(
    payload: LocationCreate,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    return create_location(db, payload, str(user.sub))

@router.get("/customers", response_model=list[Customer])
def get_manager_customers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_customers_by_manager_id(db, str(user.sub))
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
    background_tasks: BackgroundTasks,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    result = run_dispatch(db, payload, str(user.sub))
    # Push after the response is sent, so drivers' devices don't slow down dispatch.
    for route in result.routes:
        background_tasks.add_task(
            notify_driver,
            str(route.driver_id),
            "Route updated",
            f"Your route now has {route.stop_count} stop{'s' if route.stop_count != 1 else ''} to go",
            {"type": "route_updated", "route_id": str(route.route_id)},
        )
    return result

@router.post("/devices", status_code=status.HTTP_204_NO_CONTENT)
def register_device(payload: ManagerDeviceRegister, user: CurrentUser = Depends(get_current_manager)):
    register_manager_device(str(user.sub), payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.delete("/devices/{installation_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_device(installation_id: str, user: CurrentUser = Depends(get_current_manager)):
    unregister_device("manager", str(user.sub), installation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
