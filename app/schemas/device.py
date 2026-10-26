from typing import Literal

from pydantic import BaseModel, Field

# A stable id the app generates once per device (e.g. a UUID kept in local storage).
InstallationId = Field(pattern=r"^[A-Za-z0-9-]{1,64}$", examples=["3f6c1a52-8d0e-4c1b-9a77-2b5e0f4d9c11"])


class WebPushSubscription(BaseModel):
    """The browser's PushSubscription: subscription.toJSON() gives endpoint and keys.p256dh / keys.auth."""

    endpoint: str = Field(min_length=1)
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)


class ManagerDeviceRegister(BaseModel):
    installation_id: str = InstallationId
    subscription: WebPushSubscription


class DriverDeviceRegister(BaseModel):
    installation_id: str = InstallationId
    platform: Literal["fcmv1", "apns"]
    # Native FCM/APNs token (Expo: getDevicePushTokenAsync, not getExpoPushTokenAsync).
    push_token: str = Field(min_length=1)
