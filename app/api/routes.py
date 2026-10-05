"""GET /routes/active/{driver_id}"""

from fastapi import APIRouter, Depends
from app.schemas.route import ActiveRouteResponse
from app.database import get_db
from supabase import Client
from app.services.routes import get_active_route_by_driver_id
from uuid import UUID

router = APIRouter(prefix="/routes", tags=["routes"])


@router.get("/active/{driver_id}", response_model=ActiveRouteResponse)
def get_active_route(driver_id: UUID, db: Client = Depends(get_db)):
    return get_active_route_by_driver_id(db, driver_id)