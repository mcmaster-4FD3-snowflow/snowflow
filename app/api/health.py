from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from supabase import Client

from app.deps import get_db
from app.schemas.customer import Customer
from app.schemas.location import Location
from app.schemas.route import Route, RouteStatus
from app.jwt_auth import get_current_user

router = APIRouter(tags=["health"])


class DbTestResponse(BaseModel):
    status: str
    counts: dict[str, int]
    sample_customers: list[Customer]
    sample_locations: list[Location]
    active_routes: list[Route]


@router.get("/jwt")
def get_driver(user=Depends(get_current_user)):
    return {"user" : user}


@router.get("/")
def hello_world():
    return {
        "message": "Hello World from SnowFlow API!"
    }


@router.get("/db-test", response_model=DbTestResponse)
def test_database_connection(db: Client = Depends(get_db)):
    try:
        customers_res = db.table("Customer").select("*").execute()
        locations_res = db.table("Location").select("*").execute()
        routes_res = (
            db.table("Route")
            .select("*")
            .eq("status", RouteStatus.ACTIVE.value)
            .execute()
        )

        customers = [Customer.model_validate(row) for row in customers_res.data]
        locations = [Location.model_validate(row) for row in locations_res.data]
        routes = [Route.model_validate(row) for row in routes_res.data]

        return DbTestResponse(
            status="connected",
            counts={
                "customers": len(customers),
                "locations": len(locations),
                "active_routes": len(routes),
            },
            sample_customers=customers,
            sample_locations=locations,
            active_routes=routes,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")
