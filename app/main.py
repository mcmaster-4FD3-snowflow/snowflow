from fastapi import FastAPI

from app.api import dispatch, health, routes, stops, driver, manager

app = FastAPI(title="SnowFlow")

app.include_router(health.router)
app.include_router(routes.router)
app.include_router(stops.router)
app.include_router(dispatch.router)
app.include_router(driver.router)
app.include_router(manager.router)