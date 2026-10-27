from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from supabase import Client

from app.schemas.job import JobStatus
from app.schemas.route import RouteStatus
from app.schemas.route_stop import RouteStop, StopStatus
from app.services.photos import delete_stop_photo, upload_stop_photo


def _get_driver_stop(db: Client, stop_id: UUID, driver_id: UUID) -> dict:
    """A stop the driver may act on: it must belong to the driver's ACTIVE route."""
    stop_res = (
        db.table("Route_Stop")
        .select("*, Route!inner(driver_id, status)")
        .eq("id", str(stop_id))
        .eq("Route.driver_id", str(driver_id))
        .eq("Route.status", RouteStatus.ACTIVE.value)
        .execute()
    )
    if not stop_res.data:
        raise HTTPException(status_code=404, detail="Stop not found on your active route.")
    return stop_res.data[0]


def _set_stop_status(db: Client, stop_id: str, expected: StopStatus, fields: dict) -> dict:
    # Only update while the stop is still in the expected status, so a double tap can't apply twice.
    update_res = (
        db.table("Route_Stop")
        .update(fields)
        .eq("id", stop_id)
        .eq("status", expected.value)
        .execute()
    )
    if not update_res.data:
        raise HTTPException(status_code=409, detail=f"Stop is no longer {expected.value}.")
    return update_res.data[0]


_OPEN_STATUSES = [StopStatus.PENDING.value, StopStatus.EN_ROUTE.value, StopStatus.IN_PROGRESS.value]


def _next_open_stop(db: Client, route_id: str) -> dict | None:
    """The first stop in route order that isn't cleared or skipped yet."""
    next_res = (
        db.table("Route_Stop")
        .select("*")
        .eq("route_id", route_id)
        .in_("status", _OPEN_STATUSES)
        .order("sequence_order")
        .limit(1)
        .execute()
    )
    return next_res.data[0] if next_res.data else None


def start_stop(db: Client, stop_id: UUID, driver_id: UUID) -> RouteStop:
    stop = _get_driver_stop(db, stop_id, driver_id)
    if stop["status"] not in (StopStatus.PENDING.value, StopStatus.EN_ROUTE.value):
        raise HTTPException(status_code=409, detail=f"Cannot start a stop that is {stop['status']}.")

    # Stops are worked in the optimized order.
    next_stop = _next_open_stop(db, stop["route_id"])
    if next_stop is None or next_stop["id"] != stop["id"]:
        raise HTTPException(status_code=409, detail="This is not your next stop.")

    updated = _set_stop_status(db, stop["id"], StopStatus(stop["status"]), {
        "status": StopStatus.IN_PROGRESS.value,
        "arrived_at": datetime.now(timezone.utc).isoformat(),
    })

    return RouteStop.model_validate(updated)


def complete_stop(db: Client, stop_id: UUID, driver_id: UUID, photo: tuple[bytes, str] | None) -> RouteStop:
    """Mark the stop CLEARED. photo is (bytes, content type) from read_photo, or None."""
    stop = _get_driver_stop(db, stop_id, driver_id)
    if stop["status"] != StopStatus.IN_PROGRESS.value:
        raise HTTPException(status_code=409, detail=f"Cannot finish a stop that is {stop['status']}; start it first.")

    now = datetime.now(timezone.utc).isoformat()
    fields = {"status": StopStatus.CLEARED.value, "completed_at": now}

    # Upload only once the stop is known to be finishable, so rejected requests leave no files behind.
    photo_path = None
    if photo is not None:
        photo_path, fields["photo_url"] = upload_stop_photo(db, stop["route_id"], stop["id"], *photo)

    try:
        updated = _set_stop_status(db, stop["id"], StopStatus.IN_PROGRESS, fields)
    except Exception:
        if photo_path:
            delete_stop_photo(db, photo_path)
        raise

    db.table("Job").update({"status": JobStatus.COMPLETED.value}).eq("id", updated["job_id"]).execute()

    # Head to the next stop, or close the route once no stop is left to work on.
    next_stop = _next_open_stop(db, updated["route_id"])
    if next_stop is None:
        db.table("Route").update({
            "status": RouteStatus.COMPLETED.value,
            "completed_at": now,
        }).eq("id", updated["route_id"]).execute()
    elif next_stop["status"] == StopStatus.PENDING.value:
        db.table("Route_Stop").update({"status": StopStatus.EN_ROUTE.value}).eq("id", next_stop["id"]).execute()

    return RouteStop.model_validate(updated)
