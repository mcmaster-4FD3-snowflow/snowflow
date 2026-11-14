"""Authentication and role checks, exercised through real endpoints.

Tokens are signed with a locally generated ES256 key and the JWKS lookup is patched to
return it, so the real decode/validation path in app.jwt_auth runs end to end.
"""

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app import jwt_auth
from tests.conftest import DRIVER_ID, MANAGER_ID, driver_row, manager_row

PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch):
    client = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=PRIVATE_KEY.public_key()))
    monkeypatch.setattr(jwt_auth, "_jwks", lambda: client)


def make_token(key=PRIVATE_KEY, **claims) -> str:
    now = int(time.time())
    payload = {
        "sub": str(DRIVER_ID),
        "aud": "authenticated",
        "iat": now,
        "exp": now + 3600,
        "email": "driver@example.com",
        "first_name": "Dana",
        "last_name": "Driver",
        "user_role": "driver",
        **claims,
    }
    return jwt.encode(payload, key, algorithm="ES256")


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_missing_token_is_rejected(client):
    res = client.get("/driver")
    assert res.status_code in (401, 403)  # HTTPBearer's status depends on the FastAPI version


def test_non_bearer_scheme_is_rejected(client):
    res = client.get("/driver", headers={"Authorization": "Basic dXNlcjpwYXNz"})
    assert res.status_code in (401, 403)


def test_valid_driver_token_reaches_endpoint(client, monkeypatch):
    monkeypatch.setattr("app.api.driver.get_driver_row", lambda db, driver_id: driver_row())
    res = client.get("/driver", headers=auth(make_token()))
    assert res.status_code == 200
    body = res.json()
    # Names come from the JWT claims.
    assert body["first_name"] == "Dana"
    assert body["last_name"] == "Driver"


def test_valid_manager_token_reaches_endpoint(client, monkeypatch):
    monkeypatch.setattr("app.api.manager.get_manager_by_id", lambda db, manager_id: manager_row())
    token = make_token(sub=str(MANAGER_ID), user_role="manager", first_name="Mo", last_name="Manager")
    res = client.get("/manager", headers=auth(token))
    assert res.status_code == 200
    assert res.json()["first_name"] == "Mo"


def test_expired_token(client):
    past = int(time.time()) - 7200
    res = client.get("/driver", headers=auth(make_token(iat=past, exp=past + 60)))
    assert res.status_code == 401
    assert res.json()["detail"] == "Token expired"


def test_wrong_audience(client):
    res = client.get("/driver", headers=auth(make_token(aud="anon")))
    assert res.status_code == 401
    assert "Invalid audience" in res.json()["detail"]


def test_bad_signature(client):
    res = client.get("/driver", headers=auth(make_token(key=OTHER_PRIVATE_KEY)))
    assert res.status_code == 401
    assert res.json()["detail"].startswith("Invalid token")


def test_garbage_token(client, monkeypatch):
    # A real PyJWKClient raises a PyJWTError subclass for an unparseable token.
    def boom(token):
        raise jwt.DecodeError("Not enough segments")

    monkeypatch.setattr(jwt_auth, "_jwks", lambda: SimpleNamespace(get_signing_key_from_jwt=boom))
    res = client.get("/driver", headers=auth("not-a-jwt"))
    assert res.status_code == 401


def test_small_clock_drift_is_tolerated(client, monkeypatch):
    monkeypatch.setattr("app.api.driver.get_driver_row", lambda db, driver_id: driver_row())
    future = int(time.time()) + 10  # issued "in the future", within the 30s leeway
    res = client.get("/driver", headers=auth(make_token(iat=future, nbf=future)))
    assert res.status_code == 200


@pytest.mark.parametrize("path", ["/driver", "/driver/jobs", "/driver/route", "/driver/stops/completed"])
def test_manager_cannot_use_driver_endpoints(manager_client, path):
    res = manager_client.get(path)
    assert res.status_code == 403
    assert res.json()["detail"] == "Driver role required."


@pytest.mark.parametrize("path", ["/manager", "/manager/jobs", "/manager/drivers", "/manager/customers"])
def test_driver_cannot_use_manager_endpoints(driver_client, path):
    res = driver_client.get(path)
    assert res.status_code == 403
    assert res.json()["detail"] == "Manager role required."


def test_user_without_role_is_forbidden_everywhere(client):
    token = make_token(user_role=None)
    assert client.get("/driver", headers=auth(token)).status_code == 403
    assert client.get("/manager", headers=auth(token)).status_code == 403
