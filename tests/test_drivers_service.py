"""delete_driver_from_manager (app/services/drivers.py), called directly with a mocked database.

Each table gets one fake_table (tests/conftest.py), which records every call made on it.
queries() splits those calls into one list per executed query, so a test can check a select's
filters separately from an update's.
"""

from unittest.mock import MagicMock

import pytest
from postgrest.exceptions import APIError

from app.services.drivers import delete_driver_from_manager
from tests.conftest import DRIVER_ID, fake_table

DRIVER = str(DRIVER_ID)


def queries(table: MagicMock) -> list[list[tuple]]:
    """Every executed query on this table, as [(method, args), ...] in call order."""
    result, current = [], []
    for call in table.mock_calls:
        name, args, _ = call
        if name == "execute":
            result.append(current)
            current = []
        else:
            current.append((name, args))
    return result


def stop(status: str) -> dict:
    return {"id": "stop", "status": status, "Job": {"id": "job", "Location": {}}}


def route(*stop_statuses: str) -> dict:
    return {"id": "route", "driver_id": DRIVER, "status": "ACTIVE", "Route_Stop": [stop(s) for s in stop_statuses]}


@pytest.fixture
def tables():
    """Route and Driver tables. Set tables["Route"] = fake_table([...]) to choose the driver's active routes."""
    return {"Route": fake_table([]), "Driver": fake_table([])}


@pytest.fixture
def db(tables):
    mock = MagicMock()
    mock.table.side_effect = lambda name: tables[name]
    return mock


def updates(table: MagicMock) -> list[list[tuple]]:
    return [q for q in queries(table) if q and q[0][0] == "update"]


# ---- Reading the driver's routes ---------------------------------------------------------------

def test_only_looks_at_the_drivers_active_routes(db, tables):
    delete_driver_from_manager(db, DRIVER)

    select = queries(tables["Route"])[0]
    assert select[0][0] == "select"
    assert ("eq", ("driver_id", DRIVER)) in select
    assert ("eq", ("status", "ACTIVE")) in select


# ---- Refusing while work is in progress --------------------------------------------------------

def test_refuses_while_a_stop_is_in_progress(db, tables):
    tables["Route"] = fake_table([route("CLEARED", "IN_PROGRESS", "PENDING")])

    res = delete_driver_from_manager(db, DRIVER)

    assert res.status == "FAILED"
    assert res.message == "Failed to remove driver. This driver still has work that is in progress."
    assert str(res.driver_id) == DRIVER
    # Nothing is changed
    assert updates(tables["Route"]) == []
    assert updates(tables["Driver"]) == []


def test_refuses_when_the_in_progress_stop_is_on_a_later_route(db, tables):
    tables["Route"] = fake_table([route("PENDING"), route("CLEARED", "IN_PROGRESS")])

    res = delete_driver_from_manager(db, DRIVER)

    assert res.status == "FAILED"
    assert updates(tables["Route"]) == []
    assert updates(tables["Driver"]) == []


@pytest.mark.parametrize("status", ["PENDING", "EN_ROUTE", "CLEARED", "SKIPPED"])
def test_other_stop_statuses_do_not_block_removal(db, tables, status):
    tables["Route"] = fake_table([route(status)])

    res = delete_driver_from_manager(db, DRIVER)

    assert res.status == "SUCCESS"


# ---- Removing the driver -----------------------------------------------------------------------

def test_removes_driver_with_no_routes(db, tables):
    res = delete_driver_from_manager(db, DRIVER)

    assert res.status == "SUCCESS"
    assert res.message == "Driver removed successfully"
    assert str(res.driver_id) == DRIVER


def test_unassigns_the_driver_from_the_manager(db, tables):
    tables["Route"] = fake_table([route("PENDING", "EN_ROUTE")])

    delete_driver_from_manager(db, DRIVER)

    (driver_update,) = updates(tables["Driver"])
    assert driver_update == [("update", ({"manager_id": None},)), ("eq", ("id", DRIVER))]


def test_cancels_the_drivers_routes(db, tables):
    tables["Route"] = fake_table([route("CLEARED", "PENDING")])

    delete_driver_from_manager(db, DRIVER)

    (route_update,) = updates(tables["Route"])
    assert route_update[0] == ("update", ({"status": "CANCELLED"},))
    assert ("eq", ("driver_id", DRIVER)) in route_update


def test_only_active_routes_are_cancelled(db, tables):
    # The driver's COMPLETED (and already CANCELLED) routes are history and must keep their status,
    # so the cancel must be limited to ACTIVE routes, like the select above it.
    tables["Route"] = fake_table([route("PENDING")])

    delete_driver_from_manager(db, DRIVER)

    (route_update,) = updates(tables["Route"])
    assert ("eq", ("status", "ACTIVE")) in route_update


# ---- Database errors ---------------------------------------------------------------------------

def test_database_error_is_raised_to_the_endpoint(db, tables):
    # The endpoint turns APIError into a 400, so the service must let it through.
    tables["Route"] = fake_table(error=APIError({"message": "rls", "code": "42501", "details": None, "hint": None}))

    with pytest.raises(APIError):
        delete_driver_from_manager(db, DRIVER)
    assert updates(tables["Driver"]) == []
