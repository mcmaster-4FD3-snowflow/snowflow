from datetime import datetime, timezone

from fastapi import HTTPException
from supabase import Client

from app.config import settings
from app.optimizer.distance import get_duration_matrix, get_route_polyline
from app.optimizer.solver import solve_vrp
from app.schemas.dispatch import DispatchRouteSummary, DispatchRunRequest, DispatchRunResponse
from app.schemas.job import JobStatus
from app.schemas.route import RouteStatus
from app.schemas.route_stop import StopStatus

# Stops the driver hasn't started yet; these are re-planned on every run.
OPEN_STOP_STATUSES = [StopStatus.PENDING.value, StopStatus.EN_ROUTE.value]


def _point(location: dict) -> dict:
    return {
        "lat": float(location["latitude"]),
        "lng": float(location["longitude"]),
        "priority": int(location.get("priority") or 1),
    }


def run_dispatch(db: Client, payload: DispatchRunRequest, manager_id: str) -> DispatchRunResponse:
    """Plan the manager's unstarted work across their active drivers via OR-Tools and persist the routes.

    Safe to re-run mid-shift: stops in progress or finished stay put, every unstarted stop is re-planned
    together with new PENDING jobs, and each driver sets out from where they are now.
    """

    drivers_res = db.table("Driver").select("id, is_active").eq("manager_id", manager_id).execute()
    drivers = drivers_res.data or []
    active_driver_ids = [driver["id"] for driver in drivers if driver["is_active"]]

    # Every driver's current route, inactive drivers included so their unstarted stops get handed out.
    routes_by_driver: dict[str, dict] = {}
    if drivers:
        routes_res = (
            db.table("Route")
            .select("*, Route_Stop(*, Job(id, Location(latitude, longitude, priority)))")
            .in_("driver_id", [driver["id"] for driver in drivers])
            .eq("status", RouteStatus.ACTIVE.value)
            .execute()
        )
        routes_by_driver = {route["driver_id"]: route for route in routes_res.data or []}

    # Jobs to plan, keyed by id: new PENDING jobs, DISPATCHED jobs stranded on a cancelled route,
    # and unstarted stops on current routes.
    pool: dict[str, dict] = {}
    jobs_res = (
        db.table("Job")
        .select("id, status, Location!inner(latitude, longitude, priority, manager_id), Route_Stop(Route(status))")
        .in_("status", [JobStatus.PENDING.value, JobStatus.DISPATCHED.value])
        .eq("Location.manager_id", manager_id)
        .execute()
    )
    for job in jobs_res.data or []:
        on_active_route = any(
            (stop.get("Route") or {}).get("status") == RouteStatus.ACTIVE.value
            for stop in job.get("Route_Stop") or []
        )
        if job["status"] == JobStatus.PENDING.value or not on_active_route:
            pool[job["id"]] = _point(job["Location"])

    for route in routes_by_driver.values():
        for stop in route["Route_Stop"]:
            if stop["status"] in OPEN_STOP_STATUSES:
                pool[stop["job_id"]] = _point(stop["Job"]["Location"])

    if not pool or not active_driver_ids:
        raise HTTPException(
            status_code=400,
            detail="Insufficient resources: 0 jobs to dispatch or 0 active drivers found.",
        )

    # Node 0 = depot from the request, then one start node per driver already on the road, then the jobs.
    depot = {"lat": payload.depot_latitude, "lng": payload.depot_longitude}
    locations = [depot]
    starts = []
    kept_stops_by_driver: dict[str, list[dict]] = {}
    for driver_id in active_driver_ids:
        route = routes_by_driver.get(driver_id)
        kept = sorted(
            (stop for stop in (route["Route_Stop"] if route else []) if stop["status"] not in OPEN_STOP_STATUSES),
            key=lambda stop: stop["sequence_order"],
        )
        kept_stops_by_driver[driver_id] = kept
        # Set out from the lot being cleared, else the last lot finished, else the depot.
        current = next(
            (stop for stop in kept if stop["status"] == StopStatus.IN_PROGRESS.value),
            kept[-1] if kept else None,
        )
        if current is None:
            starts.append(0)
        else:
            starts.append(len(locations))
            locations.append(_point(current["Job"]["Location"]))

    job_ids = list(pool)
    first_job_node = len(locations)
    locations += [pool[job_id] for job_id in job_ids]

    # Depot and start nodes have no priority (0). Job nodes use Location.priority: 1 standard, 2 high, 3 emergency.
    priorities = [0] * first_job_node + [pool[job_id]["priority"] for job_id in job_ids]

    # Google drive-time matrix, then cluster/sequence stops across all active drivers.
    time_matrix = get_duration_matrix(locations, settings.GOOGLE_MAPS_API_KEY)
    solution = solve_vrp(time_matrix, num_vehicles=len(active_driver_ids), priorities=priorities, starts=starts)
    if solution is None:
        raise HTTPException(
            status_code=500,
            detail="Solver timed out or could not find a feasible solution.",
        )

    # Work out every route before writing anything, so a Google failure leaves the database untouched.
    plans = []
    for vehicle_id, driver_id in enumerate(active_driver_ids):
        route = routes_by_driver.get(driver_id)
        kept = kept_stops_by_driver[driver_id]
        new_nodes = [node for node in solution[vehicle_id]["stops"] if node >= first_job_node]
        had_open_stops = route is not None and any(
            stop["status"] in OPEN_STOP_STATUSES for stop in route["Route_Stop"]
        )
        if not new_nodes and not had_open_stops:
            continue  # Nothing assigned and nothing taken away: leave this driver's route as is.

        overview_polyline = ""
        if new_nodes:
            # The whole route on the map: depot, lots already worked, the newly planned lots, back to the depot.
            ordered_coords = (
                [(depot["lat"], depot["lng"])]
                + [
                    (float(stop["Job"]["Location"]["latitude"]), float(stop["Job"]["Location"]["longitude"]))
                    for stop in kept
                ]
                + [(locations[node]["lat"], locations[node]["lng"]) for node in new_nodes]
                + [(depot["lat"], depot["lng"])]
            )
            overview_polyline = get_route_polyline(ordered_coords, settings.GOOGLE_MAPS_API_KEY)

        plans.append({
            "driver_id": driver_id,
            "route": route,
            "kept": kept,
            "job_ids": [job_ids[node - first_job_node] for node in new_nodes],
            "duration_sec": solution[vehicle_id]["duration_sec"],
            "overview_polyline": overview_polyline,
        })

    now = datetime.now(timezone.utc).isoformat()

    # Inactive drivers hand their unstarted stops to the pool; close out whatever is left on their route.
    for route in routes_by_driver.values():
        if route["driver_id"] not in active_driver_ids and any(
            stop["status"] in OPEN_STOP_STATUSES for stop in route["Route_Stop"]
        ):
            db.table("Route_Stop").delete().eq("route_id", route["id"]).in_("status", OPEN_STOP_STATUSES).execute()
            _close_route_if_done(db, route, now)

    generated: list[DispatchRouteSummary] = []
    for plan in plans:
        route = plan["route"]
        if route is not None:
            # Unstarted stops are replaced by the new plan; worked stops keep their rows.
            db.table("Route_Stop").delete().eq("route_id", route["id"]).in_("status", OPEN_STOP_STATUSES).execute()
            if not plan["job_ids"]:
                _close_route_if_done(db, route, now)
                continue
            db.table("Route").update({
                "total_duration_sec": plan["duration_sec"],
                "overview_polyline": plan["overview_polyline"],
            }).eq("id", route["id"]).execute()
            route_id = route["id"]
        else:
            route_res = (
                db.table("Route")
                .insert({
                    "driver_id": plan["driver_id"],
                    "status": RouteStatus.ACTIVE.value,
                    "total_duration_sec": plan["duration_sec"],
                    "start_latitude": payload.depot_latitude,
                    "start_longitude": payload.depot_longitude,
                    "overview_polyline": plan["overview_polyline"],
                })
                .execute()
            )
            if not route_res.data:
                raise HTTPException(status_code=500, detail="Failed to persist optimized route.")
            route_id = route_res.data[0]["id"]

        # New stops follow the ones already worked. The driver heads to the first one unless mid-clearing.
        kept = plan["kept"]
        busy = any(stop["status"] == StopStatus.IN_PROGRESS.value for stop in kept)
        next_sequence = (kept[-1]["sequence_order"] if kept else 0) + 1
        stop_rows = [
            {
                "route_id": route_id,
                "job_id": job_id,
                "sequence_order": next_sequence + i,
                "status": StopStatus.EN_ROUTE.value if i == 0 and not busy else StopStatus.PENDING.value,
            }
            for i, job_id in enumerate(plan["job_ids"])
        ]
        db.table("Route_Stop").insert(stop_rows).execute()

        generated.append(
            DispatchRouteSummary(
                route_id=route_id,
                driver_id=plan["driver_id"],
                stop_count=len(stop_rows),
                total_duration_sec=plan["duration_sec"],
                overview_polyline=plan["overview_polyline"],
            )
        )

    db.table("Job").update({"status": JobStatus.DISPATCHED.value}).in_("id", job_ids).execute()

    return DispatchRunResponse(
        status="SUCCESS",
        routes_generated=len(generated),
        routes=generated,
    )


def _close_route_if_done(db: Client, route: dict, now: str) -> None:
    """After a route's unstarted stops are removed: complete it if any stop was worked, cancel it if none was."""
    worked = [stop["status"] for stop in route["Route_Stop"] if stop["status"] not in OPEN_STOP_STATUSES]
    if StopStatus.IN_PROGRESS.value in worked:
        return
    if worked:
        db.table("Route").update({
            "status": RouteStatus.COMPLETED.value,
            "completed_at": now,
        }).eq("id", route["id"]).execute()
    else:
        db.table("Route").update({"status": RouteStatus.CANCELLED.value}).eq("id", route["id"]).execute()
