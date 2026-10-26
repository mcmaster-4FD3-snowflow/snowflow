"""Azure Notification Hubs push: web push for managers, FCM/APNs for drivers.

Devices are registered as ANH installations tagged "manager:<id>" or "driver:<id>", and
notifications are sent to a tag. Sending never raises: a failed push is logged and skipped,
so it can't break job creation or dispatch.
"""

import base64
import hashlib
import hmac
import logging
import time
import urllib.parse

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

API_VERSION = "2020-06"
SAS_KEY_NAME = "DefaultFullSharedAccessSignature"

# Notification formats each audience's devices are registered with.
MANAGER_FORMATS = ["webpush"]
DRIVER_FORMATS = ["fcmv1", "apple"]


def is_configured() -> bool:
    return bool(settings.NOTIFICATION_HUB_NAMESPACE and settings.NOTIFICATION_HUB_NAME and settings.NOTIFICATION_HUB_KEY)


def _hub_url() -> str:
    return f"https://{settings.NOTIFICATION_HUB_NAMESPACE}.servicebus.windows.net/{settings.NOTIFICATION_HUB_NAME}"


def _sas_token(ttl_sec: int = 300) -> str:
    """Shared access signature for the hub, signed with its full-access key."""
    resource = urllib.parse.quote(_hub_url().lower(), safe="").lower()
    expiry = int(time.time()) + ttl_sec
    digest = hmac.new(settings.NOTIFICATION_HUB_KEY.encode(), f"{resource}\n{expiry}".encode(), hashlib.sha256).digest()
    signature = urllib.parse.quote(base64.b64encode(digest), safe="")
    return f"SharedAccessSignature sr={resource}&sig={signature}&se={expiry}&skn={SAS_KEY_NAME}"


def register_installation(installation_id: str, platform: str, push_channel: str | dict, tags: list[str]) -> None:
    """Create or replace an installation. platform: 'browser', 'fcmv1' or 'apns'. Raises on failure."""
    with httpx.Client(timeout=10.0) as client:
        resp = client.put(
            f"{_hub_url()}/installations/{installation_id}?api-version={API_VERSION}",
            headers={"Authorization": _sas_token(), "Content-Type": "application/json"},
            json={"installationId": installation_id, "platform": platform, "pushChannel": push_channel, "tags": tags},
        )
        resp.raise_for_status()


def delete_installation(installation_id: str) -> None:
    """Stop pushes to a device, e.g. on logout. Raises on failure."""
    with httpx.Client(timeout=10.0) as client:
        resp = client.delete(
            f"{_hub_url()}/installations/{installation_id}?api-version={API_VERSION}",
            headers={"Authorization": _sas_token()},
        )
        if resp.status_code != 404:
            resp.raise_for_status()


def _payload(fmt: str, title: str, body: str, data: dict[str, str]) -> dict:
    if fmt == "webpush":
        # Read by the dashboard's service worker via event.data.json().
        return {"title": title, "body": body, "data": data}
    if fmt == "fcmv1":
        # FCM data values must be strings.
        return {"message": {"notification": {"title": title, "body": body}, "data": data}}
    if fmt == "apple":
        return {"aps": {"alert": {"title": title, "body": body}, "sound": "default"}, **data}
    raise ValueError(f"Unknown notification format: {fmt}")


def send_to_tag(tag: str, formats: list[str], title: str, body: str, data: dict[str, str] | None = None) -> None:
    """Send to every device with this tag, once per format. Logs and skips failures."""
    if not is_configured():
        logger.info("Notification hub not configured; skipping push to %s.", tag)
        return

    data = data or {}
    with httpx.Client(timeout=10.0) as client:
        for fmt in formats:
            headers = {
                "Authorization": _sas_token(),
                "Content-Type": "application/json;charset=utf-8",
                "ServiceBusNotification-Format": fmt,
                "ServiceBusNotification-Tags": tag,
            }
            if fmt == "apple":
                headers["apns-push-type"] = "alert"
                headers["apns-priority"] = "10"
            try:
                resp = client.post(
                    f"{_hub_url()}/messages/?api-version={API_VERSION}",
                    headers=headers,
                    json=_payload(fmt, title, body, data),
                )
                resp.raise_for_status()
            except Exception as exc:
                logger.error("Push to %s (%s) failed: %s", tag, fmt, exc)


def notify_manager(manager_id: str, title: str, body: str, data: dict[str, str] | None = None) -> None:
    send_to_tag(f"manager:{manager_id}", MANAGER_FORMATS, title, body, data)


def notify_driver(driver_id: str, title: str, body: str, data: dict[str, str] | None = None) -> None:
    send_to_tag(f"driver:{driver_id}", DRIVER_FORMATS, title, body, data)
