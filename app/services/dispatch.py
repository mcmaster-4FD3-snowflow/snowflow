from fastapi import HTTPException
from supabase import Client

from app.config import settings
from app.optimizer.distance import get_duration_matrix, get_route_polyline
from app.optimizer.solver import solve_vrp
from app.schemas.dispatch import DispatchRouteSummary, DispatchRunRequest, DispatchRunResponse
from app.schemas.job import JobStatus
from app.schemas.route import RouteStatus
from app.schemas.route_stop import StopStatus


def run_dispatch(db: Client, payload: DispatchRunRequest, manager_id: str) -> DispatchRunResponse:
    """Assign the manager's pending jobs to their active drivers via OR-Tools and persist the routes."""

    # Pending clearing jobs at this manager's locations, plus their site coordinates.
    jobs_res = (
        db.table("Job")
        .select("id, status, Location!inner(id, latitude, longitude, priority, manager_id)")
        .eq("status", JobStatus.PENDING.value)
        .eq("Location.manager_id", manager_id)
        .execute()
    )
    # This manager's drivers flagged available for the VRP solver.
    drivers_res = (
        db.table("Driver")
        .select("id")
        .eq("is_active", True)
        .eq("manager_id", manager_id)
        .execute()
    )

    jobs = [job for job in (jobs_res.data or []) if job.get("Location")]
    drivers = drivers_res.data or []

    if not jobs or not drivers:
        raise HTTPException(
            status_code=400,
            detail="Insufficient resources: 0 pending jobs or 0 active drivers found.",
        )

    # Node 0 = depot from the request; nodes 1..n = jobs in this list order.
    locations = [
        {"lat": payload.depot_latitude, "lng": payload.depot_longitude},
        *[
            {
                "lat": float(job["Location"]["latitude"]),
                "lng": float(job["Location"]["longitude"]),
            }
            for job in jobs
        ],
    ]

    # Depot has no priority (0). Job nodes use Location.priority: 1 standard, 2 high, 3 emergency.
    priorities = [0] + [int(job["Location"].get("priority") or 1) for job in jobs]

    # Google drive-time matrix, then cluster/sequence stops across all active drivers.
    time_matrix = get_duration_matrix(locations, settings.GOOGLE_MAPS_API_KEY)
    solution = solve_vrp(time_matrix, num_vehicles=len(drivers), priorities=priorities)
    if solution is None:
        raise HTTPException(
            status_code=500,
            detail="Solver timed out or could not find a feasible solution.",
        )

    generated: list[DispatchRouteSummary] = []
    for vehicle_id, assignment in solution.items():
        # Solver path is [depot, ..., depot]; drop node 0 before writing Route_Stop rows.
        stop_nodes = [node for node in assignment["stops"] if node != 0]
        if not stop_nodes:
            continue

        driver_id = drivers[vehicle_id]["id"]
        # Replace any shift already marked ACTIVE for this driver.
        db.table("Route").update({"status": RouteStatus.CANCELLED.value}).eq(
            "driver_id", driver_id
        ).eq("status", RouteStatus.ACTIVE.value).execute()

        # Full path including depot, for the encoded map overview line.
        ordered_coords = [
            (locations[node]["lat"], locations[node]["lng"])
            for node in assignment["stops"]
        ]
        overview_polyline = get_route_polyline(
            ordered_coords, settings.GOOGLE_MAPS_API_KEY
        )

        route_res = (
            db.table("Route")
            .insert({
                "driver_id": driver_id,
                "status": RouteStatus.ACTIVE.value,
                "total_duration_sec": assignment["duration_sec"],
                "start_latitude": payload.depot_latitude,
                "start_longitude": payload.depot_longitude,
                "overview_polyline": overview_polyline,
            })
            .execute()
        )
        if not route_res.data:
            raise HTTPException(status_code=500, detail="Failed to persist optimized route.")

        route = route_res.data[0]
        stop_rows = []
        job_ids = []
        for sequence_order, node in enumerate(stop_nodes, start=1):
            # Solver node i corresponds to jobs[i - 1] because 0 is the depot.
            job = jobs[node - 1]
            job_ids.append(job["id"])
            stop_rows.append({
                "route_id": route["id"],
                "job_id": job["id"],
                "sequence_order": sequence_order,
                # The driver heads to the first stop as soon as the route is dispatched.
                "status": StopStatus.EN_ROUTE.value if sequence_order == 1 else StopStatus.PENDING.value,
            })

        db.table("Route_Stop").insert(stop_rows).execute()
        db.table("Job").update({"status": JobStatus.DISPATCHED.value}).in_(
            "id", job_ids
        ).execute()

        generated.append(
            DispatchRouteSummary(
                route_id=route["id"],
                driver_id=driver_id,
                stop_count=len(stop_rows),
                total_duration_sec=assignment["duration_sec"],
                overview_polyline=overview_polyline,
            )
        )

    if not generated:
        raise HTTPException(
            status_code=500,
            detail="Solver timed out or could not find a feasible solution.",
        )

    return DispatchRunResponse(
        status="SUCCESS",
        routes_generated=len(generated),
        routes=generated,
    )
