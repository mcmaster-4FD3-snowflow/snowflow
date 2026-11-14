"""Driver endpoints: /driver, /driver/report-issue, /driver/jobs/completed, /driver/route, /driver/jobs, /driver/stops/completed, /driver/stops/{stop_id}/start, /driver/stops/{stop_id}/done, /driver/devices"""

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from postgrest.exceptions import APIError
from supabase import Client

from app.deps import get_db
from app.jwt_auth import get_current_driver
from app.schemas.current_user import CurrentUser
from app.schemas.device import DriverDeviceRegister
from app.schemas.driver import Driver
from app.schemas.issue import ReportIssueRequest, ReportIssuenResponse
from app.schemas.job import Job, JobWithLocation
from app.schemas.route import ActiveRouteResponse
from app.schemas.route_stop import RouteStop, RouteStopWithLocation
from app.services.devices import register_driver_device, unregister_device
from app.services.drivers import get_driver_row
from app.services.jobs import get_jobs_by_driver_id
from app.services.photos import read_photo
from app.services.routes import get_active_route_by_driver_id, get_completed_stops_by_driver_id
from app.services.stops import complete_stop, start_stop

router = APIRouter(prefix="/driver", tags=["driver"])

@router.get("", response_model=Driver)
def get_driver(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        driver_row = get_driver_row(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

    if driver_row is None:
        raise HTTPException(status_code=404, detail="Driver not found for this user")

    # Names come from the JWT claims (added by the custom access token hook), since RLS blocks reading the Profile table.
    return Driver.model_validate({
        **driver_row,
        "first_name": user.first_name,
        "last_name": user.last_name,
    })

@router.post("/report-issue", response_model=ReportIssuenResponse)
def report_issue(payload: ReportIssueRequest, user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        db.table("Issue").insert({
            "creator_id": str(user.sub),
            "job_id": str(payload.job_id),
            "reason": payload.reason,
            "additional_details": payload.additional_details,
        }).execute()
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

    return ReportIssuenResponse(status="SUCCESS", message="Issue successfully reported")

@router.get("/jobs/completed", response_model=list[Job])
def get_completed_jobs(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        job_res = db.table("v_completed_jobs_by_user").select("*").eq("driver_id", str(user.sub)).execute()


        return [Job.model_validate(row) for row in job_res.data]
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/route", response_model=ActiveRouteResponse)
def get_active_route(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    return get_active_route_by_driver_id(db, user.sub)

@router.get("/jobs", response_model=list[JobWithLocation])
def get_driver_jobs(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        return get_jobs_by_driver_id(db, str(user.sub))
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")

@router.get("/stops/completed", response_model=list[RouteStopWithLocation])
def get_completed_stops(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        return get_completed_stops_by_driver_id(db, user.sub)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")

@router.patch("/stops/{stop_id}/start", response_model=RouteStop)
def start_route_stop(stop_id: UUID, user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    return start_stop(db, stop_id, user.sub)

@router.patch("/stops/{stop_id}/done", response_model=RouteStop)
def complete_route_stop(
    stop_id: UUID,
    photo: UploadFile | None = File(None, description="Proof-of-service photo (JPEG, PNG, WebP or HEIC, max 10 MB)"),
    user: CurrentUser = Depends(get_current_driver),
    db: Client = Depends(get_db),
):
    return complete_stop(db, stop_id, user.sub, read_photo(photo) if photo else None)

@router.post("/devices", status_code=status.HTTP_204_NO_CONTENT)
def register_device(payload: DriverDeviceRegister, user: CurrentUser = Depends(get_current_driver)):
    register_driver_device(str(user.sub), payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.delete("/devices/{installation_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_device(installation_id: str, user: CurrentUser = Depends(get_current_driver)):
    unregister_device("driver", str(user.sub), installation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.patch("/change-password", response_model=Driver)
def reset_password(new_password: str, user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        db.auth.set_session(access_token=user["access_token"], refresh_token="")
        db.auth.update_user(attributes={"password": new_password})
        
        return get_driver()
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occurred: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")
