from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import dispatch, health, routes, stops, driver, manager
from app.config import settings

app = FastAPI(title="SnowFlow")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router)
app.include_router(routes.router)
app.include_router(stops.router)
app.include_router(dispatch.router)
app.include_router(driver.router)
app.include_router(manager.router)