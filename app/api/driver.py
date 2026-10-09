from fastapi import APIRouter, Depends, HTTPException
from supabase import Client
from app.jwt_auth import get_current_user

from app.deps import get_db
from app.schemas.driver import Driver
from app.schemas.route import Route

router = APIRouter(tags=["driver"])

@router.get("/driver", response_model=Driver)
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        driver_res = db.table("Driver").select("*").eq("id", user["sub"]).execute()

        return Driver.model_validate(driver_res.data[0])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@router.get("/driver/routes", response_model=list[Route])
def get_driver(user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        routes_res = db.table("Route").select("*, Driver!inner(id)").eq("id", user["sub"]).execute()
        return [Route.model_validate(row) for row in routes_res.data]

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

