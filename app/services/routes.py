from uuid import UUID

from fastapi import HTTPException
from supabase import Client

from app.schemas.route import ActiveRouteResponse, ActiveRouteStop, Route, RouteStatus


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
        .select("*, Job(id, Location(name, address, latitude, longitude, priority))")
        .eq("route_id", route["id"])
        .order("sequence_order")
        .execute()
    )

    stops: list[ActiveRouteStop] = []
    for stop in stops_res.data or []:
        job = stop.get("Job") or {}
        location = job.get("Location") or {}
        stops.append(
            ActiveRouteStop(
                stop_id=stop["id"],
                job_id=stop["job_id"],
                sequence_order=stop["sequence_order"],
                status=stop["status"],
                name=location.get("name") or "",
                address=location.get("address") or "",
                latitude=float(location.get("latitude") or 0),
                longitude=float(location.get("longitude") or 0),
                priority=int(location.get("priority") or 1),
                photo_url=stop.get("photo_url"),
            )
        )

    return ActiveRouteResponse(
        route_id=route["id"],
        total_duration_sec=route["total_duration_sec"],
        depot_latitude=route["start_latitude"],
        depot_longitude=route["start_longitude"],
        overview_polyline=route.get("overview_polyline") or "",
        stops=stops,
    )
