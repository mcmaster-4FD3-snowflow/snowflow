from fastapi import APIRouter, Depends, HTTPException
from supabase import Client
from app.jwt_auth import get_current_user

from app.deps import get_db
from app.schemas.driver import Driver
from app.schemas.route import Route
from app.schemas.manager import Manager
from app.schemas.job import Job
from app.schemas.job import JobStatus

router = APIRouter(tags=["manager"])

@router.get("/manager", response_model=Manager)
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        manager_res = db.table("Manager").select("*").eq("id", user["sub"]).execute()

        return Manager.model_validate(manager_res.data[0])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/manager/routes", response_model=list[Route])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        routes_res = db.table("Route").select("""*, Driver!inner(id, Manager!inner(id))""").eq("Driver.Manager.id", user["sub"]).execute()

        return [Route.model_validate(row) for row in routes_res.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")
    
@router.get("/jobs", response_model=list[Job])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        job_res = db.table("Job").select("*").execute()

        return [Job.model_validate(row) for row in job_res.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs/assigned", response_model=list[Job])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        job_res = db.table("Job").select("*").eq("status:", JobStatus.DISPATCHED).execute()

        return [Job.model_validate(row) for row in job_res.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs/unassigned", response_model=list[Job])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        job_res = db.table("Job").select("*").eq("status:", JobStatus.PENDING).execute()

        return [Job.model_validate(row) for row in job_res.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/jobs/completed", response_model=list[Job])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        job_res = db.table("Job").select("*").eq("status:", JobStatus.COMPLETED).execute()

        return [Job.model_validate(row) for row in job_res.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/manager/drivers", response_model=list[Driver])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        drivers_res = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", user["sub"]).execute()
        return [Driver.model_validate(row) for row in drivers_res.data]

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/manager/drivers/active", response_model=list[Driver])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        drivers_res = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", user["sub"]).eq("is_active", True).execute()
        return [Driver.model_validate(row) for row in drivers_res.data]

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/manager/drivers/inactive", response_model=list[Driver])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        drivers_res = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", user["sub"]).eq("is_active", False).execute()
        return [Driver.model_validate(row) for row in drivers_res.data]

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")



   

