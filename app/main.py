from fastapi import FastAPI
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from contextlib import asynccontextmanager
from app.api import dispatch, health, routes, stops, driver
from app.database import get_db
from app.services.weather import evaluate_weather_triggers

scheduler = AsyncIOScheduler()
@asynccontextmanager
async def lifespan(app: FastAPI):

    scheduler.add_job(
        evaluate_weather_triggers,
        trigger="interval",
        hours=6,
        args=[get_db()],
        id="weather_monitor_job",
        replace_existing=True,
        max_instances=1,
        next_run_time=datetime.now(),  # run immediately, then every 6h
    )
    scheduler.start()

    yield

    scheduler.shutdown(wait=False)

app = FastAPI(title="SnowFlow", lifespan=lifespan)

app.include_router(health.router)
app.include_router(routes.router)
app.include_router(stops.router)
app.include_router(dispatch.router)
app.include_router(driver.router)