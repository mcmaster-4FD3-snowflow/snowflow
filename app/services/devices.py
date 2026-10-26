from fastapi import HTTPException

from app.schemas.device import DriverDeviceRegister, ManagerDeviceRegister
from app.services import push


def _installation_id(role: str, user_id: str, client_installation_id: str) -> str:
    # Prefixed with the user so one user can't overwrite or delete another user's device.
    return f"{role}-{user_id}-{client_installation_id}"


def _call_hub(action, *args) -> None:
    if not push.is_configured():
        raise HTTPException(status_code=503, detail="Push notifications are not configured.")
    try:
        action(*args)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Notification hub request failed: {e}")


def register_manager_device(manager_id: str, payload: ManagerDeviceRegister) -> None:
    _call_hub(
        push.register_installation,
        _installation_id("manager", manager_id, payload.installation_id),
        "browser",
        payload.subscription.model_dump(),
        [f"manager:{manager_id}"],
    )


def register_driver_device(driver_id: str, payload: DriverDeviceRegister) -> None:
    _call_hub(
        push.register_installation,
        _installation_id("driver", driver_id, payload.installation_id),
        payload.platform,
        payload.push_token,
        [f"driver:{driver_id}"],
    )


def unregister_device(role: str, user_id: str, client_installation_id: str) -> None:
    _call_hub(push.delete_installation, _installation_id(role, user_id, client_installation_id))
