"""GET /routes/active"""

from fastapi import APIRouter, Depends
from supabase import Client

from app.deps import get_db
from app.jwt_auth import get_current_driver
from app.schemas.current_user import CurrentUser
from app.schemas.route import ActiveRouteResponse
from app.services.routes import get_active_route_by_driver_id

router = APIRouter(prefix="/routes", tags=["routes"])


@router.get("/active", response_model=ActiveRouteResponse)
def get_active_route(
    user: CurrentUser = Depends(get_current_driver),
    db: Client = Depends(get_db),
):
    return get_active_route_by_driver_id(db, user.sub)
