"""GET /routes/active/{driver_id}"""

from fastapi import APIRouter

router = APIRouter(prefix="/routes", tags=["routes"])
