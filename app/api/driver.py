from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from supabase import Client
from app.jwt import get_current_user

from app.deps import get_db
from app.schemas.driver import Driver
router = APIRouter(tags=["driver"])

@router.get("/driver", response_model=Driver)
def get_driver(id: int, user=Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        driver_res = db.table("Driver").select("*").eq("id", user["sub"]).execute()

        driver = [Driver.model_validate(row) for row in driver_res.data]

        return driver
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

