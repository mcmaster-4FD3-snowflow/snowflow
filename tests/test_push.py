"""Push sending tests: the hub settings and httpx are faked, so nothing reaches Azure, except the live tests at the end, which use the real hub in .env."""

import base64
import hashlib
import hmac
import logging
import re
import urllib.parse

import httpx
import pytest

from app.services import push

HUB_URL = "https://test-ns.servicebus.windows.net/test-hub"
MESSAGES_URL = f"{HUB_URL}/messages/?api-version=2020-06"


@pytest.fixture
def hub(monkeypatch):
    """Configure a fake hub and record every HTTP request push.py makes. Set .status to make the hub fail."""

    class FakeClient:
        requests = []
        status = 201
        raise_error = None

        def __init__(self, *_, **__):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def _respond(self, method, url, headers=None, json=None):
            FakeClient.requests.append({"method": method, "url": url, "headers": headers or {}, "json": json})
            if FakeClient.raise_error:
                raise FakeClient.raise_error
            return httpx.Response(FakeClient.status, request=httpx.Request(method, url))

        def post(self, url, headers=None, json=None):
            return self._respond("POST", url, headers, json)

        def put(self, url, headers=None, json=None):
            return self._respond("PUT", url, headers, json)

        def delete(self, url, headers=None):
            return self._respond("DELETE", url, headers)

    FakeClient.requests = []
    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_NAMESPACE", "test-ns")
    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_NAME", "test-hub")
    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_KEY", "test-key")
    monkeypatch.setattr(push.httpx, "Client", FakeClient)
    return FakeClient


def test_notify_driver_sends_fcm_to_driver_tag(hub):
    push.notify_driver("d1", "Route updated", "3 stops to go", {"type": "route_updated", "route_id": "r1"})

    [req] = hub.requests
    assert (req["method"], req["url"]) == ("POST", MESSAGES_URL)
    assert req["headers"]["ServiceBusNotification-Format"] == "fcmv1"
    assert req["headers"]["ServiceBusNotification-Tags"] == "driver:d1"
    assert req["json"] == {
        "message": {
            "notification": {"title": "Route updated", "body": "3 stops to go"},
            "data": {"type": "route_updated", "route_id": "r1"},
        }
    }


def test_notify_manager_sends_browser_push_to_manager_tag(hub):
    push.notify_manager("m1", "Snow alert", "2 new clearing jobs ready for dispatch", {"type": "new_jobs", "count": "2"})

    [req] = hub.requests
    assert req["headers"]["ServiceBusNotification-Format"] == "browser"
    assert req["headers"]["ServiceBusNotification-Tags"] == "manager:m1"
    assert req["json"] == {"title": "Snow alert", "body": "2 new clearing jobs ready for dispatch", "data": {"type": "new_jobs", "count": "2"}}


def test_no_data_sends_empty_data(hub):
    push.notify_manager("m1", "Hi", "There")

    assert hub.requests[0]["json"]["data"] == {}


def test_skips_sending_when_hub_not_configured(hub, monkeypatch):
    monkeypatch.setattr(push.settings, "NOTIFICATION_HUB_KEY", None)

    push.notify_driver("d1", "Route updated", "3 stops to go")

    assert hub.requests == []


@pytest.mark.parametrize("status", [401, 404, 500])
def test_hub_error_is_logged_not_raised(hub, caplog, status):
    hub.status = status

    with caplog.at_level(logging.ERROR, logger=push.__name__):
        push.notify_driver("d1", "Route updated", "3 stops to go")

    assert "Push to driver:d1 (fcmv1) failed" in caplog.text


def test_network_error_is_logged_not_raised(hub, caplog):
    hub.raise_error = httpx.ConnectError("no route to host")

    with caplog.at_level(logging.ERROR, logger=push.__name__):
        push.notify_manager("m1", "Snow alert", "1 new clearing job ready for dispatch")

    assert "no route to host" in caplog.text


def test_failed_format_does_not_stop_the_next(hub, monkeypatch):
    calls = []
    original = hub._respond

    def fail_first(self, method, url, headers=None, json=None):
        calls.append(headers["ServiceBusNotification-Format"])
        if len(calls) == 1:
            raise httpx.ConnectError("down")
        return original(self, method, url, headers, json)

    monkeypatch.setattr(hub, "_respond", fail_first)

    push.send_to_tag("driver:d1", ["browser", "fcmv1"], "T", "B")

    assert calls == ["browser", "fcmv1"]
    assert [r["headers"]["ServiceBusNotification-Format"] for r in hub.requests] == ["fcmv1"]


def test_unknown_format_is_logged_not_raised(hub, caplog):
    with caplog.at_level(logging.ERROR, logger=push.__name__):
        push.send_to_tag("driver:d1", ["apple"], "T", "B")

    assert "Unknown notification format: apple" in caplog.text
    assert hub.requests == []


def test_sas_token_is_signed_with_hub_key(hub, monkeypatch):
    monkeypatch.setattr(push.time, "time", lambda: 1_000_000)

    token = push._sas_token(ttl_sec=300)

    assert token.startswith("SharedAccessSignature ")
    fields = dict(part.split("=", 1) for part in token.removeprefix("SharedAccessSignature ").split("&"))
    resource = urllib.parse.quote(HUB_URL.lower(), safe="").lower()
    expected_sig = base64.b64encode(hmac.new(b"test-key", f"{resource}\n1000300".encode(), hashlib.sha256).digest())
    assert fields == {
        "sr": resource,
        "sig": urllib.parse.quote(expected_sig, safe=""),
        "se": "1000300",
        "skn": "DefaultFullSharedAccessSignature",
    }


def test_every_send_is_authorized(hub):
    push.notify_driver("d1", "T", "B")

    assert hub.requests[0]["headers"]["Authorization"].startswith("SharedAccessSignature sr=")


def test_register_installation_puts_device_with_tags(hub):
    hub.status = 200

    push.register_installation("driver-d1-abc", "fcmv1", "fcm-token", ["driver:d1"])

    [req] = hub.requests
    assert (req["method"], req["url"]) == ("PUT", f"{HUB_URL}/installations/driver-d1-abc?api-version=2020-06")
    assert req["json"] == {"installationId": "driver-d1-abc", "platform": "fcmv1", "pushChannel": "fcm-token", "tags": ["driver:d1"]}


def test_register_installation_raises_on_hub_error(hub):
    hub.status = 401

    with pytest.raises(httpx.HTTPStatusError):
        push.register_installation("driver-d1-abc", "fcmv1", "fcm-token", ["driver:d1"])


def test_delete_installation_ignores_already_deleted(hub):
    hub.status = 404

    push.delete_installation("driver-d1-abc")

    assert hub.requests[0]["method"] == "DELETE"


def test_delete_installation_raises_on_hub_error(hub):
    hub.status = 500

    with pytest.raises(httpx.HTTPStatusError):
        push.delete_installation("driver-d1-abc")


# Live tests: real Azure hub from .env, real devices. Every run sends "Snowflow test" to each registered device.
#   pytest tests/test_push.py -k live -s      # only these, with the hub's answers printed


def _registered_tags() -> list[str]:
    resp = httpx.get(
        f"{push._hub_url()}/registrations/?api-version=2015-01",
        headers={"Authorization": push._sas_token()},
        timeout=10,
    )
    resp.raise_for_status()
    return list(dict.fromkeys(re.findall(r"(?:driver|manager):[0-9a-fA-F-]{36}", resp.text)))


def test_live_hub_accepts_credentials():
    assert push.is_configured(), "NOTIFICATION_HUB_NAMESPACE / NAME / KEY are not set in .env"

    tags = _registered_tags()

    print(f"\nregistered: {tags}")
    assert tags, "no devices registered; open the app or dashboard and log in first"


def test_live_send_to_every_registered_device():
    results = {}
    for tag in _registered_tags():
        formats = push.MANAGER_FORMATS if tag.startswith("manager:") else push.DRIVER_FORMATS
        for fmt in formats:
            resp = httpx.post(
                f"{push._hub_url()}/messages/?api-version={push.API_VERSION}",
                headers={
                    "Authorization": push._sas_token(),
                    "Content-Type": "application/json;charset=utf-8",
                    "ServiceBusNotification-Format": fmt,
                    "ServiceBusNotification-Tags": tag,
                },
                json=push._payload(fmt, "Snowflow test", "Live test notification from pytest", {"type": "test"}),
                timeout=15,
            )
            results[f"{tag} [{fmt}]"] = f"{resp.status_code} {resp.text[:200]}".strip()

    print("\n" + "\n".join(f"{target} -> {outcome}" for target, outcome in results.items()))
    assert results and all(outcome == "201" for outcome in results.values()), results
