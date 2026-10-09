from fastapi import APIRouter, Depends, HTTPException
from supabase import Client
from app.jwt_auth import get_current_user
from app.schemas.current_user import CurrentUser

from app.deps import get_db
from app.schemas.driver import Driver
from app.schemas.route import Route

router = APIRouter(tags=["driver"])

@router.get("/driver", response_model=Driver)
def get_driver(user: CurrentUser = Depends(get_current_user), db: Client = Depends(get_db)):
    try:
        driver_res = db.table("Driver").select("*").eq("id", str(user.sub)).execute()

        return Driver.model_validate(driver_res.data[0])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")


