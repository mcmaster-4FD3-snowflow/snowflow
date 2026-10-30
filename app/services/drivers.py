from supabase import Client

from app.schemas.driver import Driver,UpdateDriverRequest,UpdateDriverResponse


def get_driver_row(db: Client, driver_id: str) -> dict | None:
    driver_res = db.table("Driver").select("*").eq("id", driver_id).execute()
    return driver_res.data[0] if driver_res.data else None


def get_drivers_by_manager_id(db: Client, manager_id: str, is_active: bool | None = None) -> list[Driver]:
    query = db.table("Driver").select("*, Manager!inner(id)").eq("Manager.id", manager_id)
    if is_active is not None:
        query = query.eq("is_active", is_active)
    return [Driver.model_validate(row) for row in query.execute().data]

def update_driver(db: Client, driver_id: str, payload: UpdateDriverRequest):
    db.table("Driver").update({**payload.model_dump(mode="json")}).eq("id", driver_id).execute()

    response = UpdateDriverResponse()

    response.driver_id = driver_id
    response.message = "Driver infomration updated successfully"
    response.status = "SUCCESS"

    return UpdateDriverResponse.model_validate(response)

def delete_driver(db: Client, driver_id: str):
    response = db.table("Driver").delete().eq("id", driver_id).execute()

    return Driver.model_validate(response.data[0])

