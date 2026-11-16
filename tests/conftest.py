"""Shared fixtures for endpoint tests.

Endpoints are tested through FastAPI's TestClient with the database and the
service layer mocked out, so no test ever talks to Supabase or Google Maps.
"""

import os

# Settings are read at import time (app.config / app.database), so dummy values must be in
# place before the app is imported. Real environment variables win over .env, which keeps
# the tests off the real Supabase project even when a developer has a .env file.
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"
os.environ["SUPABASE_KEY"] = "eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoiYW5vbiJ9.test-signature"
os.environ["SUPABASE_JWT"] = "test-jwt-secret"
os.environ["GOOGLE_MAPS_API_KEY"] = "test-google-key"
os.environ["CORS_ORIGINS"] = '["http://localhost:3000"]'

from datetime import datetime, timezone  # noqa: E402
from unittest.mock import MagicMock  # noqa: E402
from uuid import UUID, uuid4  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.deps import get_db  # noqa: E402
from app.jwt_auth import get_current_user  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.current_user import CurrentUser  # noqa: E402
from app.schemas.profile import UserRole  # noqa: E402

NOW = datetime(2026, 1, 15, 8, 30, tzinfo=timezone.utc).isoformat()

DRIVER_ID = UUID("11111111-1111-1111-1111-111111111111")
MANAGER_ID = UUID("22222222-2222-2222-2222-222222222222")


def make_user(role: UserRole | None, user_id: UUID) -> CurrentUser:
    return CurrentUser(
        sub=user_id,
        email=f"{role.value if role else 'nobody'}@example.com",
        first_name="Test",
        last_name=(role.value.title() if role else "User"),
        user_role=role,
    )


def fake_table(data=None, error: Exception | None = None) -> MagicMock:
    """A Supabase table mock: any chain of query-builder calls ends in .execute() -> data."""
    table = MagicMock()
    for method in ("select", "eq", "neq", "in_", "order", "insert", "update", "delete", "limit", "single"):
        getattr(table, method).return_value = table
    if error is not None:
        table.execute.side_effect = error
    else:
        table.execute.return_value = MagicMock(data=data if data is not None else [])
    return table


@pytest.fixture(autouse=True)
def no_weather_scheduler(monkeypatch):
    """`with TestClient(app)` runs the lifespan; keep it from starting the weather job against the real client."""
    monkeypatch.setattr(main.scheduler, "add_job", lambda *args, **kwargs: None)
    monkeypatch.setattr(main.scheduler, "start", lambda *args, **kwargs: None)
    monkeypatch.setattr(main.scheduler, "shutdown", lambda *args, **kwargs: None)


@pytest.fixture
def db():
    """Mocked Supabase client injected in place of the real one."""
    mock = MagicMock()
    app.dependency_overrides[get_db] = lambda: mock
    yield mock
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def client(db):
    """Unauthenticated client (no user override): the real JWT dependency runs."""
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _client_as(user: CurrentUser, db: MagicMock):
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


@pytest.fixture
def driver_user() -> CurrentUser:
    return make_user(UserRole.DRIVER, DRIVER_ID)


@pytest.fixture
def manager_user() -> CurrentUser:
    return make_user(UserRole.MANAGER, MANAGER_ID)


@pytest.fixture
def driver_client(db, driver_user):
    with _client_as(driver_user, db) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def manager_client(db, manager_user):
    with _client_as(manager_user, db) as c:
        yield c
    app.dependency_overrides.clear()


# ---- Sample rows shaped like what Supabase returns -------------------------------------------

def location_row(**overrides) -> dict:
    return {
        "id": str(uuid4()),
        "customer_id": str(uuid4()),
        "manager_id": str(MANAGER_ID),
        "name": "Westdale Plaza",
        "address": "1 Main St W, Hamilton, ON",
        "latitude": 43.2609,
        "longitude": -79.9192,
        "priority": 2,
        "created_at": NOW,
        **overrides,
    }


def job_row(**overrides) -> dict:
    return {
        "id": str(uuid4()),
        "location_id": str(uuid4()),
        "status": "PENDING",
        "triggered_by": "MANUAL",
        "trigger_depth_cm": None,
        "created_at": NOW,
        **overrides,
    }


def job_with_location_row(**overrides) -> dict:
    loc = location_row()
    return {**job_row(location_id=loc["id"]), "location": loc, **overrides}


def customer_row(**overrides) -> dict:
    return {
        "id": str(uuid4()),
        "manager_id": str(MANAGER_ID),
        "company_name": "Westdale Plaza Inc.",
        "contact_name": "Maria Chen",
        "email": "maria.chen@westdaleplaza.ca",
        "phone": "905-555-0142",
        "created_at": NOW,
        **overrides,
    }


def driver_row(**overrides) -> dict:
    return {
        "id": str(DRIVER_ID),
        "phone_number": "905-555-0100",
        "truck_identifier": "TRUCK-7",
        "is_active": True,
        "created_at": NOW,
        **overrides,
    }


def manager_row(**overrides) -> dict:
    return {
        "id": str(MANAGER_ID),
        "phone": "905-555-0199",
        "department": "Operations",
        "created_at": NOW,
        **overrides,
    }


def route_row(**overrides) -> dict:
    return {
        "id": str(uuid4()),
        "driver_id": str(DRIVER_ID),
        "status": "ACTIVE",
        "total_duration_sec": 3600,
        "start_latitude": 43.2609,
        "start_longitude": -79.9192,
        "overview_polyline": "abc123",
        "dispatched_at": NOW,
        "completed_at": None,
        **overrides,
    }


def route_stop_row(**overrides) -> dict:
    return {
        "id": str(uuid4()),
        "route_id": str(uuid4()),
        "job_id": str(uuid4()),
        "sequence_order": 1,
        "status": "PENDING",
        "arrived_at": None,
        "completed_at": None,
        "photo_url": None,
        **overrides,
    }


def route_stop_with_location_row(**overrides) -> dict:
    return {
        **route_stop_row(),
        "name": "Westdale Plaza",
        "address": "1 Main St W, Hamilton, ON",
        "latitude": 43.2609,
        "longitude": -79.9192,
        "priority": 2,
        **overrides,
    }

def issue_row(**overrides) -> dict:
    return {
        "id": str(uuid4()),
        "reason":"reporting",
        "status":"OPEN",
        "creator_id":str(uuid4()),
        "additional_details":"issue",
        "job_id":str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        ** overrides,
    }
