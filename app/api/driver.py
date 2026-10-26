from fastapi import APIRouter, Depends, HTTPException
from supabase import Client
from app.jwt_auth import get_current_driver
from app.schemas.current_user import CurrentUser
from postgrest.exceptions import APIError

from app.deps import get_db
from app.schemas.driver import Driver
from app.schemas.issue import ReportIssueRequest, ReportIssuenResponse

router = APIRouter(tags=["driver"])

@router.get("/driver", response_model=Driver)
def get_driver(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        driver_res = db.table("Driver").select("*").eq("id", str(user.sub)).execute()
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")

    if not driver_res.data:
        raise HTTPException(status_code=404, detail="Driver not found for this user")

    # Names come from the JWT claims (added by the custom access token hook), since RLS blocks reading the Profile table.
    return Driver.model_validate({
        **driver_res.data[0],
        "first_name": user.first_name,
        "last_name": user.last_name,
    })


@router.post("/report-issue", response_model=ReportIssuenResponse)
def report_issue(payload: ReportIssueRequest, user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    response = ReportIssuenResponse()
    try:
        db.table("Issue").insert({"creator_id": user.sub, 
                                    "job_id": payload.job_id, 
                                    "reason": payload.reason, 
                                    "additional_details":payload.additional_details}).execute()

        response.status = "SUCCESS"
        response.message = "Issue succesfully reported"

        return ReportIssuenResponse.model_validate(response)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


@router.post("/jobs/completed", response_model=ReportIssuenResponse)
def report_issue(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    response = ReportIssuenResponse()
    try:
        db.table("v_completed_jobs_by_user") .select("*").eq("driver_id", user.sub).execute()

        response.status = "SUCCESS"
        response.message = "Issue succesfully reported"

        return ReportIssuenResponse.model_validate(response)
    except APIError as e:
        raise HTTPException(status_code=400, detail=f"Database error occured: {str(e)}")
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Unexpected error occured: {str(e)}")


