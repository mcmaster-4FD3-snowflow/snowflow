from fastapi import APIRouter, Depends, status
from supabase import Client

from app.database import get_db
from app.schemas.dispatch import DispatchRunRequest, DispatchRunResponse
from app.services.dispatch import run_dispatch

router = APIRouter(prefix="/dispatch", tags=["dispatch"])


@router.post("/run", response_model=DispatchRunResponse, status_code=status.HTTP_201_CREATED)
def run_optimization_and_dispatch(
    payload: DispatchRunRequest,
    db: Client = Depends(get_db),
):
    return run_dispatch(db, payload)
