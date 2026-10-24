from fastapi import HTTPException
from supabase import Client
import requests

from app.config import settings
from app.schemas.location import Location, LocationCreate

def geocode_address(address: str) -> tuple[float, float]:
    resp = requests.get(
        "https://maps.googleapis.com/maps/api/geocode/json",
        params={"address": address, "key": settings.GOOGLE_MAPS_API_KEY},
        timeout=10,
    )
    body = resp.json() if resp.status_code == 200 else {}
    if body.get("status") == "ZERO_RESULTS":
        raise HTTPException(status_code=400, detail=f"Address not found: {address}")
    if body.get("status") != "OK":
        raise HTTPException(
            status_code=502,
            detail=f"Geocoding failed [{resp.status_code} {body.get('status')}]: {body.get('error_message', resp.text)}",
        )

    point = body["results"][0]["geometry"]["location"]
    return point["lat"], point["lng"]

def create_location(db: Client, payload: LocationCreate, manager_id: str) -> Location:
    # Geocode before writing anything, so a bad address doesn't leave a customer behind.
    if payload.latitude is None:
        latitude, longitude = geocode_address(payload.address)
    else:
        latitude, longitude = payload.latitude, payload.longitude

    if payload.customer is not None:
        customer_res = (
            db.table("Customer")
            .insert({**payload.customer.model_dump(mode="json"), "manager_id": manager_id})
            .execute()
        )
        customer_id = customer_res.data[0]["id"]
    else:
        customer_id = str(payload.customer_id)
        owned_res = db.table("Customer").select("id").eq("id", customer_id).eq("manager_id", manager_id).execute()
        if not owned_res.data:
            raise HTTPException(status_code=400, detail=f"Customer not found for this manager: {customer_id}")

    location_res = (
        db.table("Location")
        .insert({
            "customer_id": customer_id,
            "manager_id": manager_id,
            "name": payload.name,
            "address": payload.address,
            "latitude": latitude,
            "longitude": longitude,
            "priority": payload.priority,
        })
        .execute()
    )
    return Location.model_validate(location_res.data[0])


def get_locations_by_manager_id(db: Client, manager_id: str) -> list[Location]:
    locations_res = db.table("Location").select("*").eq("manager_id", manager_id).order("name").execute()
    return [Location.model_validate(row) for row in locations_res.data]
