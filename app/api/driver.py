"""Driver endpoints: /driver, /driver/route"""

from fastapi import APIRouter, Depends, HTTPException
from supabase import Client

from app.deps import get_db
from app.jwt_auth import get_current_driver
from app.schemas.current_user import CurrentUser
from app.schemas.driver import Driver
from app.schemas.route import ActiveRouteResponse
from app.services.drivers import get_driver_row
from app.services.routes import get_active_route_by_driver_id

router = APIRouter(prefix="/driver", tags=["driver"])

@router.get("", response_model=Driver)
def get_driver(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    try:
        driver_row = get_driver_row(db, str(user.sub))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

    if driver_row is None:
        raise HTTPException(status_code=404, detail="Driver not found for this user")

    # Names come from the JWT claims (added by the custom access token hook), since RLS blocks reading the Profile table.
    return Driver.model_validate({
        **driver_row,
        "first_name": user.first_name,
        "last_name": user.last_name,
    })

@router.get("/route", response_model=ActiveRouteResponse)
def get_active_route(user: CurrentUser = Depends(get_current_driver), db: Client = Depends(get_db)):
    return get_active_route_by_driver_id(db, user.sub)
