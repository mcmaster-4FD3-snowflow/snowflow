import logging
import httpx
from supabase import Client

from app.services.push import notify_manager

logger = logging.getLogger(__name__)

OPENMETEO_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_FALLBACK_THRESHOLD_CM = 5.00


def get_snowfall_for_locations(locations: list[dict], past_hours: int = 6, forecast_hours: int = 3) -> list[float]:
    """
    Synchronously fetches snowfall data via httpx for a batch of coordinates.
    """
    lats = [str(float(loc["latitude"])) for loc in locations]
    lons = [str(float(loc["longitude"])) for loc in locations]

    params = {
        "latitude": ",".join(lats),
        "longitude": ",".join(lons),
        "hourly": "snowfall",
        "past_hours": past_hours,
        "forecast_hours": forecast_hours,
        "timezone": "auto"
    }

    try:
        # Standard synchronous client matches your def routes
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(OPENMETEO_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.error(f"Failed to fetch weather from Open-Meteo: {exc}")
        return []

    weather_results = data if isinstance(data, list) else [data]

    accumulated = []
    for weather in weather_results:
        snow_series = weather.get("hourly", {}).get("snowfall", [])
        accumulated.append(round(sum(snow_series), 2))

    return accumulated


async def evaluate_weather_triggers(db: Client, past_hours: int = 6, forecast_hours: int = 3) -> list[str]:
    """
    Uses your existing Supabase Client to evaluate snowfall and insert pending jobs.
    """
    # 1. Fetch active jobs to exclude sites already being serviced
    active_jobs_res = (
        db.table("Job")
        .select("location_id")
        .in_("status", ["PENDING", "DISPATCHED"])
        .execute()
    )
    active_location_ids = {row["location_id"] for row in (active_jobs_res.data or [])}

    # 2. Fetch all locations
    locations_res = db.table("Location").select("*").execute()
    all_locations = locations_res.data or []

    # Exclude locations that already have open jobs
    locations_to_check = [
        loc for loc in all_locations if loc["id"] not in active_location_ids
    ]

    if not locations_to_check:
        logger.info("No candidate locations require snow evaluation.")
        return []

    # 3. Query Open-Meteo
    snow_levels = get_snowfall_for_locations(locations_to_check, past_hours, forecast_hours)
    if not snow_levels:
        return []

    jobs_to_insert = []
    # 4. Compare observed snowfall against threshold
    for loc, snow_cm in zip(locations_to_check, snow_levels):
        # Fallback to default if threshold_cm is not yet added to the table
        threshold_cm = float(loc.get("threshold_cm") or DEFAULT_FALLBACK_THRESHOLD_CM)
        snow_cm = 4
        if snow_cm >= threshold_cm:
            logger.info(
                f"Snow threshold triggered for {loc.get('name')} ({loc['id']}): "
                f"{snow_cm} cm >= {threshold_cm} cm"
            )
            jobs_to_insert.append({
                "location_id": loc["id"],
                "status": "PENDING",
                "triggered_by": "SNOWFALL_THRESHOLD",
                "trigger_depth_cm": snow_cm
            })

    # 5. Insert created jobs in batch into Supabase
    if not jobs_to_insert:
        return []
    insert_res = db.table("Job").insert(jobs_to_insert).execute()
    inserted = insert_res.data or []

    # 6. Tell each manager how many of their locations got a new job
    manager_by_location = {loc["id"]: loc.get("manager_id") for loc in locations_to_check}
    new_jobs_by_manager: dict[str, int] = {}
    for row in inserted:
        manager_id = manager_by_location.get(row["location_id"])
        if manager_id:
            new_jobs_by_manager[manager_id] = new_jobs_by_manager.get(manager_id, 0) + 1
    for manager_id, count in new_jobs_by_manager.items():
        notify_manager(
            manager_id,
            "Snow alert",
            f"{count} new clearing job{'s' if count != 1 else ''} ready for dispatch",
            {"type": "new_jobs", "count": str(count)},
        )

    return [row["id"] for row in inserted]