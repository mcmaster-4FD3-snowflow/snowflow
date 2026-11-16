from supabase import Client

from app.database import user_scoped_client
from app.schemas.driver import Driver,UpdateDriverRequest,UpdateDriverResponse
from app.schemas.route import RouteStatus
from app.schemas.route_stop import StopStatus

def get_driver_row(db: Client, driver_id: str) -> dict | None:
    driver_res = db.table("Driver").select("*").eq("id", driver_id).execute()
    return driver_res.data[0] if driver_res.data else None


def get_drivers_by_manager_id(
    db: Client,
    manager_id: str,
    is_active: bool | None = None,
    access_token: str | None = None,
) -> list[Driver]:
    query = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", manager_id)
    if is_active is not None:
        query = query.eq("is_active", is_active)
    rows = query.execute().data
    profiles = _driver_profiles([row["id"] for row in rows], access_token)
    return [
        Driver.model_validate({
            **row,
            "first_name": profiles.get(row["id"], {}).get("first_name"),
            "last_name": profiles.get(row["id"], {}).get("last_name"),
            "email": profiles.get(row["id"], {}).get("email"),
        })
        for row in rows
    ]


def _driver_profiles(driver_ids: list[str], access_token: str | None) -> dict[str, dict]:
    if not driver_ids or not access_token:
        return {}
    profiles = (
        user_scoped_client(access_token)
        .table("Profile")
        .select("id, first_name, last_name, email")
        .in_("id", driver_ids)
        .execute()
        .data
    )
    return {profile["id"]: profile for profile in profiles}

def update_driver_info(db: Client, driver_id: str, payload: UpdateDriverRequest):
    update_data = {}
    
    if payload.phone_number is not None:
        update_data["phone_number"] = payload.phone_number
    if payload.truck_identifier is not None:
        update_data["truck_identifier"] = payload.truck_identifier

    if update_data:
        db.table("Driver").update(update_data).eq("id", driver_id).execute()

    response = UpdateDriverResponse(    
                        driver_id = driver_id,
                        message = "Driver infomration updated successfully",
                        status = "SUCCESS"
                )

    return UpdateDriverResponse.model_validate(response)

def delete_driver_from_manager(db: Client, driver_id: str):
    response = UpdateDriverResponse(    
                    driver_id = driver_id,
                    message = "",
    )

    routes_res = (
        db.table("Route")
        .select("*, Route_Stop(*, Job(id, Location(latitude, longitude, priority)))")
        .eq("driver_id", driver_id)
        .eq("status", RouteStatus.ACTIVE.value)
        .execute()
    )

    for route in routes_res.data:
        for stop in route["Route_Stop"]:
            if stop["status"] in StopStatus.IN_PROGRESS:
                response.message = "Failed to remove driver. This driver still has work that is in progress."
                response.status = "FAILED" 
                return response

    routes_res = (
            db.table("Route")
            .update({"status" : RouteStatus.CANCELLED})
            .eq("driver_id", driver_id)
            .eq("status", RouteStatus.ACTIVE.value)  # completed routes are history; leave them as they are
            .execute()
    )    

    routes_res = (
            db.table("Driver")
            .update({"manager_id" : None})
            .eq("id", driver_id)
            .execute()
    )

    response.message = "Driver removed successfully"
    response.status = "SUCCESS"     

    return UpdateDriverResponse.model_validate(response)

