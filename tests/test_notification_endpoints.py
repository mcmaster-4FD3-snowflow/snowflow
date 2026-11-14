"""Device registration endpoints and the dispatch push: auth, Supabase and the hub are faked."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import manager as manager_api
from app.deps import get_db
from app.jwt_auth import get_current_driver, get_current_manager
from app.main import app
from app.schemas.current_user import CurrentUser
from app.schemas.dispatch import DispatchRouteSummary, DispatchRunResponse
from app.services import push

USER_ID = uuid4()
INSTALLATION_ID = "3f6c1a52-8d0e-4c1b-9a77-2b5e0f4d9c11"
SUBSCRIPTION = {"endpoint": "https://push.example/abc", "p256dh": "key", "auth": "secret"}


@pytest.fixture
def client():
    user = CurrentUser(sub=USER_ID)
    app.dependency_overrides[get_current_driver] = lambda: user
    app.dependency_overrides[get_current_manager] = lambda: user
    app.dependency_overrides[get_db] = lambda: None
    # Not used as a context manager, so the lifespan (weather scheduler) doesn't start.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def hub(monkeypatch):
    """Record hub calls made through push.register_installation / delete_installation. Set .error to make them fail."""

    class Hub:
        registered = []
        deleted = []
        error = None

    def register(installation_id, platform, push_channel, tags):
        if Hub.error:
            raise Hub.error
        Hub.registered.append((installation_id, platform, push_channel, tags))

    def delete(installation_id):
        if Hub.error:
            raise Hub.error
        Hub.deleted.append(installation_id)

    Hub.registered, Hub.deleted = [], []
    monkeypatch.setattr(push, "is_configured", lambda: True)
    monkeypatch.setattr(push, "register_installation", register)
    monkeypatch.setattr(push, "delete_installation", delete)
    return Hub


def test_driver_registers_fcm_device(client, hub):
    resp = client.post("/driver/devices", json={"installation_id": INSTALLATION_ID, "push_token": "fcm-token"})

    assert resp.status_code == 204
    assert hub.registered == [(f"driver-{USER_ID}-{INSTALLATION_ID}", "fcmv1", "fcm-token", [f"driver:{USER_ID}"])]


def test_manager_registers_browser_device(client, hub):
    resp = client.post("/manager/devices", json={"installation_id": INSTALLATION_ID, "subscription": SUBSCRIPTION})

    assert resp.status_code == 204
    assert hub.registered == [(f"manager-{USER_ID}-{INSTALLATION_ID}", "browser", SUBSCRIPTION, [f"manager:{USER_ID}"])]


def test_driver_platform_field_is_ignored(client, hub):
    resp = client.post("/driver/devices", json={"installation_id": INSTALLATION_ID, "push_token": "t", "platform": "apns"})

    assert resp.status_code == 204
    assert hub.registered[0][1] == "fcmv1"


@pytest.mark.parametrize("role", ["driver", "manager"])
def test_unregister_deletes_own_installation(client, hub, role):
    resp = client.delete(f"/{role}/devices/{INSTALLATION_ID}")

    assert resp.status_code == 204
    assert hub.deleted == [f"{role}-{USER_ID}-{INSTALLATION_ID}"]


@pytest.mark.parametrize(
    "body",
    [
        {"installation_id": "bad id!", "push_token": "t"},
        {"installation_id": "x" * 65, "push_token": "t"},
        {"installation_id": INSTALLATION_ID, "push_token": ""},
        {"installation_id": INSTALLATION_ID},
    ],
)
def test_driver_rejects_invalid_body(client, hub, body):
    assert client.post("/driver/devices", json=body).status_code == 422
    assert hub.registered == []


def test_manager_rejects_incomplete_subscription(client, hub):
    resp = client.post("/manager/devices", json={"installation_id": INSTALLATION_ID, "subscription": {"endpoint": "https://x"}})

    assert resp.status_code == 422
    assert hub.registered == []


def test_returns_503_when_hub_not_configured(client, hub, monkeypatch):
    monkeypatch.setattr(push, "is_configured", lambda: False)

    resp = client.post("/driver/devices", json={"installation_id": INSTALLATION_ID, "push_token": "t"})

    assert resp.status_code == 503
    assert hub.registered == []


@pytest.mark.parametrize("method, path", [("post", "/driver/devices"), ("delete", f"/manager/devices/{INSTALLATION_ID}")])
def test_returns_502_when_hub_rejects(client, hub, method, path):
    hub.error = RuntimeError("401 Unauthorized")
    kwargs = {"json": {"installation_id": INSTALLATION_ID, "push_token": "t"}} if method == "post" else {}

    resp = getattr(client, method)(path, **kwargs)

    assert resp.status_code == 502
    assert "401 Unauthorized" in resp.json()["detail"]


def _dispatch_result(*stop_counts):
    routes = [
        DispatchRouteSummary(route_id=uuid4(), driver_id=uuid4(), stop_count=n, total_duration_sec=600, overview_polyline="")
        for n in stop_counts
    ]
    return DispatchRunResponse(routes_generated=len(routes), routes=routes)


@pytest.fixture
def driver_pushes(monkeypatch):
    sent = []
    monkeypatch.setattr(manager_api, "notify_driver", lambda driver_id, title, body, data: sent.append((driver_id, title, body, data)))
    return sent


DEPOT = {"depot_latitude": 43.26, "depot_longitude": -79.92}


def test_dispatch_notifies_each_driver_with_their_route(client, driver_pushes, monkeypatch):
    result = _dispatch_result(3, 1)
    monkeypatch.setattr(manager_api, "run_dispatch", lambda db, payload, manager_id: result)

    resp = client.post("/manager/dispatch/run", json=DEPOT)

    assert resp.status_code == 201
    r1, r2 = result.routes
    assert driver_pushes == [
        (str(r1.driver_id), "Route updated", "Your route now has 3 stops to go", {"type": "route_updated", "route_id": str(r1.route_id)}),
        (str(r2.driver_id), "Route updated", "Your route now has 1 stop to go", {"type": "route_updated", "route_id": str(r2.route_id)}),
    ]


def test_dispatch_with_no_routes_sends_nothing(client, driver_pushes, monkeypatch):
    monkeypatch.setattr(manager_api, "run_dispatch", lambda db, payload, manager_id: _dispatch_result())

    assert client.post("/manager/dispatch/run", json=DEPOT).status_code == 201
    assert driver_pushes == []


def test_dispatch_still_succeeds_when_hub_is_down(client, monkeypatch):
    """Uses the real notify_driver, so a broken hub must not turn a successful dispatch into an error."""
    import httpx

    class DownClient:
        def __init__(self, *_, **__):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def post(self, *_, **__):
            raise httpx.ConnectError("hub unreachable")

    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_NAMESPACE", "ns")
    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_NAME", "hub")
    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_KEY", "key")
    monkeypatch.setattr(push.httpx, "Client", DownClient)
    monkeypatch.setattr(manager_api, "run_dispatch", lambda db, payload, manager_id: _dispatch_result(2))

    resp = client.post("/manager/dispatch/run", json=DEPOT)

    assert resp.status_code == 201
    assert resp.json()["routes_generated"] == 1
