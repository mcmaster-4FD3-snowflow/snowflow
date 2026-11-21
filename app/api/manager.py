"""Manager endpoints: /manager, /manager/routes, /manager/drivers/*, /manager/jobs/*, /manager/locations, /manager/customers, /manager/devices, /manager/dispatch/run"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from supabase import Client
from uuid import UUID
import traceback

from app.deps import get_db
from app.jwt_auth import get_current_manager
from app.schemas.current_user import CurrentUser
from postgrest.exceptions import APIError
from app.schemas.customer import Customer, CustomerCreate
from app.schemas.device import ManagerDeviceRegister
from app.schemas.dispatch import DispatchRunRequest, DispatchRunResponse
from app.schemas.driver import Driver,UpdateDriverRequest,UpdateDriverResponse
from app.schemas.job import AssignedJob, JobImportRequest, JobStatus, JobWithLocation, JobUpdate
from app.schemas.location import Location, LocationCreate
from app.schemas.manager import Manager
from app.schemas.route import Route
from app.schemas.issue import Issue
from app.services.issues import get_issues_by_manager_id
from app.services.customers import create_customer, get_customers_by_manager_id
from app.services.devices import register_manager_device, unregister_device
from app.services.dispatch import run_dispatch
from app.services.drivers import get_drivers_by_manager_id, update_driver_info, delete_driver_from_manager
from app.services.jobs import create_jobs, get_assigned_jobs_by_manager_id, get_jobs_by_manager_id, update_job_info
from app.services.locations import create_location, get_locations_by_manager_id
from app.services.managers import get_manager_by_id
from app.services.push import notify_driver
from app.services.routes import get_routes_by_manager_id

router = APIRouter(prefix="/manager", tags=["manager"])

@router.get("", response_model=Manager)
def get_manager(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        manager = get_manager_by_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")
    if manager is None:
        raise HTTPException(status_code=404, detail="Manager not found for this user")

    # Names come from the JWT claims (added by the custom access token hook), since RLS blocks reading the Profile table.
    return Manager.model_validate({
            **manager,
            "first_name": user.first_name,
            "last_name": user.last_name,
        })

@router.get("/routes", response_model=list[Route])
def get_manager_routes(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_routes_by_manager_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/jobs", response_model=list[JobWithLocation])
def get_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.post("/jobs", response_model=list[JobWithLocation], status_code=status.HTTP_201_CREATED)
def import_jobs(
    payload: JobImportRequest,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    return create_jobs(db, payload, str(user.sub))

@router.patch("/jobs/{id}", response_model=list[JobWithLocation], status_code=status.HTTP_201_CREATED)
def update_job(
    id: UUID,
    payload: JobUpdate,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    return update_job_info(db, payload, id)

@router.get("/jobs/assigned", response_model=list[AssignedJob])
def get_assigned_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_assigned_jobs_by_manager_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/jobs/unassigned", response_model=list[JobWithLocation])
def get_unassigned_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub), JobStatus.PENDING)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/jobs/completed", response_model=list[JobWithLocation])
def get_completed_jobs(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_manager_id(db, str(user.sub), JobStatus.COMPLETED)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/locations", response_model=list[Location])
def get_manager_locations(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_locations_by_manager_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.post("/locations", response_model=Location, status_code=status.HTTP_201_CREATED)
def add_location(
    payload: LocationCreate,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    # No catch-all here: the service raises its own 400s (unknown customer, address not found).
    return create_location(db, payload, str(user.sub))

@router.get("/customers", response_model=list[Customer])
def get_manager_customers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_customers_by_manager_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.post("/customers", response_model=Customer, status_code=status.HTTP_201_CREATED)
def add_customer(
    payload: CustomerCreate,
    user: CurrentUser = Depends(get_current_manager),
    db: Client = Depends(get_db),
):
    try:
        return create_customer(db, payload, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/drivers", response_model=list[Driver])
def get_manager_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_drivers_by_manager_id(db, str(user.sub), access_token=user.access_token)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/drivers/active", response_model=list[Driver])
def get_active_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_drivers_by_manager_id(db, str(user.sub), is_active=True, access_token=user.access_token)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/drivers/inactive", response_model=list[Driver])
def get_inactive_drivers(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        return get_drivers_by_manager_id(db, str(user.sub), is_active=False, access_token=user.access_token)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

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

@router.patch("/change-password", response_model=Manager)
def reset_password(new_password: str, user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:
        db.auth.set_session(access_token=user["access_token"], refresh_token="")
        db.auth.update_user(attributes={"password": new_password})
        
        return get_manager()
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.patch("/update-driver/{id}", response_model=UpdateDriverResponse)
def update_driver(id: UUID, payload: UpdateDriverRequest, user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:        
        return update_driver_info(db, str(id), payload)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.delete("/delete-driver/{id}", response_model=UpdateDriverResponse)
def delete_driver(id: UUID, user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:        
        return delete_driver_from_manager(db, str(id))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        traceback.print_exc() 
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/issues", response_model=list[Issue])
def get_issues(user: CurrentUser = Depends(get_current_manager), db: Client = Depends(get_db)):
    try:        
        return get_issues_by_manager_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        traceback.print_exc() 
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")
