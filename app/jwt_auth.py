import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.config import settings
from app.schemas.current_user import CurrentUser

security = HTTPBearer()

_jwks_client: PyJWKClient | None = None


def _jwks() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = PyJWKClient(
            f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
        )
    return _jwks_client


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> CurrentUser:
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token,
            _jwks().get_signing_key_from_jwt(token).key,
            algorithms=["ES256"],
            audience="authenticated",
            # Tolerates small clock drift between this server and Supabase, which otherwise
            # rejects freshly issued tokens as "not yet valid (iat)".
            leeway=30,
        )
        return CurrentUser.model_validate({**payload, "access_token": token})
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidAudienceError:
        raise HTTPException(
            status_code=401,
            detail="Invalid audience (token aud must be 'authenticated')",
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}")


def get_current_driver(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_driver:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Driver role required.")
    return user


def get_current_manager(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required.")
    return user
