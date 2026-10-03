"""POST /dispatch/run"""

from fastapi import APIRouter

router = APIRouter(prefix="/dispatch", tags=["dispatch"])
