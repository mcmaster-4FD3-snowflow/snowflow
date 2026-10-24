from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from contextlib import asynccontextmanager

from app.api import driver, health, manager
from app.config import settings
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router)
app.include_router(driver.router)
app.include_router(manager.router)