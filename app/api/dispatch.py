from fastapi import APIRouter, Depends, HTTPException, status
from supabase import Client

from app.deps import get_db
from app.jwt_auth import get_current_user
from app.schemas.current_user import CurrentUser
from app.schemas.dispatch import DispatchRunRequest, DispatchRunResponse
from app.schemas.profile import UserRole
from app.services.dispatch import run_dispatch

router = APIRouter(prefix="/dispatch", tags=["dispatch"])


@router.post("/run", response_model=DispatchRunResponse, status_code=status.HTTP_201_CREATED)
def run_optimization_and_dispatch(
    payload: DispatchRunRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Client = Depends(get_db),
):
    if user.user_role != UserRole.MANAGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager role required.",
        )
    return run_dispatch(db, payload)
