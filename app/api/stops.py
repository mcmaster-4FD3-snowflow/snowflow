"""PATCH /stops/{stop_id}/clear"""

from fastapi import APIRouter

router = APIRouter(prefix="/stops", tags=["stops"])
