from uuid import UUID

from fastapi import HTTPException
from supabase import Client

from app.schemas.route import ActiveRouteResponse, Route, RouteStatus
from app.schemas.route_stop import RouteStopWithLocation, StopStatus

STOP_SELECT = "*, Job(id, Location(name, address, latitude, longitude, priority))"


def _to_stop_with_location(stop: dict) -> RouteStopWithLocation:
    """A Route_Stop row selected with STOP_SELECT, with its job's location flattened in."""
    location = (stop.get("Job") or {}).get("Location") or {}
    return RouteStopWithLocation.model_validate({
        **stop,
        "name": location.get("name") or "",
        "address": location.get("address") or "",
        "latitude": float(location.get("latitude") or 0),
        "longitude": float(location.get("longitude") or 0),
        "priority": int(location.get("priority") or 1),
    })


def get_routes_by_manager_id(db: Client, manager_id: str) -> list[Route]:
    routes_res = db.table("Route").select("*, Driver!inner(manager_id)").eq("Driver.manager_id", manager_id).execute()
    return [Route.model_validate(row) for row in routes_res.data]


def get_active_route_by_driver_id(db: Client, driver_id: UUID) -> ActiveRouteResponse:
    route_res = (
        db.table("Route")
        .select("*")
        .eq("driver_id", str(driver_id))
        .eq("status", RouteStatus.ACTIVE.value)
        .limit(1)
        .execute()
    )
    if not route_res.data:
        raise HTTPException(
            status_code=404,
            detail="No active route found for the specified driver.",
        )

    route = route_res.data[0]
    stops_res = (
        db.table("Route_Stop")
        .select(STOP_SELECT)
        .eq("route_id", route["id"])
        .order("sequence_order")
        .execute()
    )

    stops = [_to_stop_with_location(stop) for stop in stops_res.data or []]

    return ActiveRouteResponse(
        route_id=route["id"],
        total_duration_sec=route["total_duration_sec"],
        depot_latitude=route["start_latitude"],
        depot_longitude=route["start_longitude"],
        overview_polyline=route.get("overview_polyline") or "",
        stops=stops,
    )


def get_completed_stops_by_driver_id(db: Client, driver_id: UUID) -> list[RouteStopWithLocation]:
    """Stops the driver cleared on any of their routes, most recent first."""
    stops_res = (
        db.table("Route_Stop")
        .select(f"{STOP_SELECT}, Route!inner(driver_id)")
        .eq("Route.driver_id", str(driver_id))
        .eq("status", StopStatus.CLEARED.value)
        .order("completed_at", desc=True)
        .execute()
    )
    return [_to_stop_with_location(stop) for stop in stops_res.data or []]
