"""Manager endpoint tests (/manager/*). Services are patched where app.api.manager imports them.

/manager/dispatch/run is covered in test_dispatch.py.
"""

from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from postgrest.exceptions import APIError

from app.schemas.customer import Customer
from app.schemas.driver import UpdateDriverResponse
from app.schemas.job import JobStatus
from app.schemas.location import Location
from tests.conftest import (
    MANAGER_ID,
    customer_row,
    driver_row,
    job_with_location_row,
    location_row,
    manager_row,
    route_row,
    issue_row,
)

API = "app.api.manager"


def api_error(message="boom") -> APIError:
    return APIError({"message": message, "code": "PGRST000", "details": None, "hint": None})


def raiser(exc):
    def _raise(*args, **kwargs):
        raise exc
    return _raise


# ---- GET /manager ----------------------------------------------------------------------------

class TestGetManager:
    def test_returns_profile_with_names_from_token(self, manager_client, monkeypatch):
        fake = MagicMock(return_value=manager_row())
        monkeypatch.setattr(f"{API}.get_manager_by_id", fake)

        res = manager_client.get("/manager")

        assert res.status_code == 200
        body = res.json()
        assert body["id"] == str(MANAGER_ID)
        assert body["department"] == "Operations"
        assert (body["first_name"], body["last_name"]) == ("Test", "Manager")
        assert fake.call_args.args[1] == str(MANAGER_ID)

    def test_not_found(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.get_manager_by_id", lambda db, mid: None)
        res = manager_client.get("/manager")
        assert res.status_code == 404
        assert res.json()["detail"] == "Manager not found for this user"

    def test_database_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.get_manager_by_id", raiser(api_error()))
        assert manager_client.get("/manager").status_code == 400

    def test_unexpected_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.get_manager_by_id", raiser(RuntimeError("x")))
        assert manager_client.get("/manager").status_code == 500


# ---- Simple list endpoints: same shape, same error handling ----------------------------------

LIST_ENDPOINTS = [
    # path, service name, sample rows, extra args the service must receive after (db, manager_id)
    ("/manager/routes", "get_routes_by_manager_id", lambda: [route_row()], ()),
    ("/manager/jobs", "get_jobs_by_manager_id", lambda: [job_with_location_row()], ()),
    ("/manager/jobs/unassigned", "get_jobs_by_manager_id", lambda: [job_with_location_row()], (JobStatus.PENDING,)),
    ("/manager/jobs/completed", "get_jobs_by_manager_id",
     lambda: [job_with_location_row(status="COMPLETED")], (JobStatus.COMPLETED,)),
    ("/manager/jobs/assigned", "get_assigned_jobs_by_manager_id",
     lambda: [{**job_with_location_row(status="DISPATCHED"), "route_id": str(uuid4()), "driver_id": str(uuid4())}], ()),
    ("/manager/locations", "get_locations_by_manager_id", lambda: [location_row()], ()),
    ("/manager/customers", "get_customers_by_manager_id", lambda: [customer_row()], ()),
    ("/manager/drivers", "get_drivers_by_manager_id", lambda: [driver_row()], ()),
]
LIST_IDS = [p for p, *_ in LIST_ENDPOINTS]


@pytest.mark.parametrize("path,service,rows,extra", LIST_ENDPOINTS, ids=LIST_IDS)
def test_list_endpoint_returns_rows(manager_client, monkeypatch, path, service, rows, extra):
    data = rows()
    fake = MagicMock(return_value=data)
    monkeypatch.setattr(f"{API}.{service}", fake)

    res = manager_client.get(path)

    assert res.status_code == 200
    assert [r["id"] for r in res.json()] == [r["id"] for r in data]
    args = fake.call_args.args
    assert args[1] == str(MANAGER_ID)
    assert tuple(args[2:]) == extra


@pytest.mark.parametrize("path,service,rows,extra", LIST_ENDPOINTS, ids=LIST_IDS)
def test_list_endpoint_empty(manager_client, monkeypatch, path, service, rows, extra):
    monkeypatch.setattr(f"{API}.{service}", MagicMock(return_value=[]))
    res = manager_client.get(path)
    assert res.status_code == 200
    assert res.json() == []


@pytest.mark.parametrize("path,service,rows,extra", LIST_ENDPOINTS, ids=LIST_IDS)
def test_list_endpoint_database_error_is_400(manager_client, monkeypatch, path, service, rows, extra):
    monkeypatch.setattr(f"{API}.{service}", raiser(api_error("rls")))
    res = manager_client.get(path)
    assert res.status_code == 400
    assert res.json()["detail"].startswith("Database error occurred")


@pytest.mark.parametrize("path,service,rows,extra", LIST_ENDPOINTS, ids=LIST_IDS)
def test_list_endpoint_unexpected_error_is_500(manager_client, monkeypatch, path, service, rows, extra):
    monkeypatch.setattr(f"{API}.{service}", raiser(RuntimeError("kaboom")))
    res = manager_client.get(path)
    assert res.status_code == 500
    assert "kaboom" in res.json()["detail"]


def test_assigned_jobs_include_route_and_driver(manager_client, monkeypatch):
    route_id, driver_id = uuid4(), uuid4()
    row = {**job_with_location_row(status="DISPATCHED"), "route_id": str(route_id), "driver_id": str(driver_id)}
    monkeypatch.setattr(f"{API}.get_assigned_jobs_by_manager_id", lambda db, mid: [row])

    body = manager_client.get("/manager/jobs/assigned").json()

    assert body[0]["route_id"] == str(route_id)
    assert body[0]["driver_id"] == str(driver_id)
    assert body[0]["location"]["address"] == "1 Main St W, Hamilton, ON"


@pytest.mark.parametrize("path,is_active", [("/manager/drivers/active", True), ("/manager/drivers/inactive", False)])
def test_drivers_filtered_by_active_flag(manager_client, monkeypatch, path, is_active):
    fake = MagicMock(return_value=[driver_row(is_active=is_active)])
    monkeypatch.setattr(f"{API}.get_drivers_by_manager_id", fake)

    res = manager_client.get(path)

    assert res.status_code == 200
    assert res.json()[0]["is_active"] is is_active
    assert fake.call_args.kwargs == {"is_active": is_active}


@pytest.mark.parametrize("path", ["/manager/drivers/active", "/manager/drivers/inactive"])
def test_drivers_filtered_errors(manager_client, monkeypatch, path):
    monkeypatch.setattr(f"{API}.get_drivers_by_manager_id", raiser(api_error()))
    assert manager_client.get(path).status_code == 400
    monkeypatch.setattr(f"{API}.get_drivers_by_manager_id", raiser(RuntimeError()))
    assert manager_client.get(path).status_code == 500


# ---- POST /manager/jobs ----------------------------------------------------------------------

class TestImportJobs:
    def test_creates_jobs(self, manager_client, monkeypatch):
        loc_ids = [str(uuid4()), str(uuid4())]
        created = [job_with_location_row(location_id=lid, triggered_by="MANUAL") for lid in loc_ids]
        fake = MagicMock(return_value=created)
        monkeypatch.setattr(f"{API}.create_jobs", fake)

        res = manager_client.post("/manager/jobs", json={"jobs": [{"location_id": lid} for lid in loc_ids]})

        assert res.status_code == 201
        assert [j["location_id"] for j in res.json()] == loc_ids
        _, payload, manager_id = fake.call_args.args
        assert [str(j.location_id) for j in payload.jobs] == loc_ids
        assert manager_id == str(MANAGER_ID)

    @pytest.mark.parametrize("body", [
        {},
        {"jobs": []},
        {"jobs": [{"location_id": "not-a-uuid"}]},
        {"jobs": [{"location_id": str(uuid4())}] * 501},
    ], ids=["missing", "empty", "bad-uuid", "too-many"])
    def test_invalid_payload_is_422(self, manager_client, monkeypatch, body):
        fake = MagicMock()
        monkeypatch.setattr(f"{API}.create_jobs", fake)
        assert manager_client.post("/manager/jobs", json=body).status_code == 422
        fake.assert_not_called()

    def test_unknown_location_is_400(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.create_jobs", raiser(HTTPException(400, "Locations not found for this manager: x")))
        res = manager_client.post("/manager/jobs", json={"jobs": [{"location_id": str(uuid4())}]})
        assert res.status_code == 400
        assert "Locations not found" in res.json()["detail"]


# ---- POST /manager/locations -----------------------------------------------------------------

class TestAddLocation:
    def payload(self, **overrides):
        return {"customer_id": str(uuid4()), "name": "Westdale Plaza", "address": "1 Main St W", **overrides}

    def test_creates_location_with_geocoding(self, manager_client, monkeypatch):
        fake = MagicMock(side_effect=lambda db, p, mid: Location.model_validate(
            location_row(customer_id=str(p.customer_id), name=p.name, address=p.address)
        ))
        monkeypatch.setattr(f"{API}.create_location", fake)

        res = manager_client.post("/manager/locations", json=self.payload())

        assert res.status_code == 201
        assert res.json()["name"] == "Westdale Plaza"
        _, payload, manager_id = fake.call_args.args
        assert payload.latitude is None and payload.longitude is None
        assert manager_id == str(MANAGER_ID)

    def test_creates_location_with_coordinates(self, manager_client, monkeypatch):
        fake = MagicMock(return_value=Location.model_validate(location_row()))
        monkeypatch.setattr(f"{API}.create_location", fake)

        res = manager_client.post("/manager/locations", json=self.payload(latitude=43.2, longitude=-79.9, priority=3))

        assert res.status_code == 201
        payload = fake.call_args.args[1]
        assert (payload.latitude, payload.longitude, payload.priority) == (43.2, -79.9, 3)

    @pytest.mark.parametrize("overrides", [
        {"latitude": 43.2},                       # only one coordinate
        {"longitude": -79.9},
        {"latitude": 91, "longitude": 0},         # out of range
        {"latitude": 0, "longitude": -181},
        {"priority": 0},
        {"priority": 4},
        {"name": ""},
        {"address": ""},
        {"customer_id": "nope"},
    ])
    def test_invalid_payload_is_422(self, manager_client, monkeypatch, overrides):
        fake = MagicMock()
        monkeypatch.setattr(f"{API}.create_location", fake)
        assert manager_client.post("/manager/locations", json=self.payload(**overrides)).status_code == 422
        fake.assert_not_called()

    @pytest.mark.parametrize("detail", ["Customer not found for this manager: x", "Address not found: 1 Main St W"])
    def test_service_400s_propagate(self, manager_client, monkeypatch, detail):
        monkeypatch.setattr(f"{API}.create_location", raiser(HTTPException(400, detail)))
        res = manager_client.post("/manager/locations", json=self.payload())
        assert res.status_code == 400
        assert res.json()["detail"] == detail


# ---- POST /manager/customers -----------------------------------------------------------------

class TestAddCustomer:
    def payload(self, **overrides):
        return {"company_name": "Westdale Plaza Inc.", "phone": "905-555-0142", **overrides}

    def test_creates_customer(self, manager_client, monkeypatch):
        fake = MagicMock(side_effect=lambda db, p, mid: Customer.model_validate(
            customer_row(company_name=p.company_name, phone=p.phone, contact_name=p.contact_name, email=p.email)
        ))
        monkeypatch.setattr(f"{API}.create_customer", fake)

        res = manager_client.post("/manager/customers", json=self.payload(contact_name="Maria"))

        assert res.status_code == 201
        assert res.json()["company_name"] == "Westdale Plaza Inc."
        assert res.json()["contact_name"] == "Maria"
        assert fake.call_args.args[2] == str(MANAGER_ID)

    @pytest.mark.parametrize("overrides", [{"company_name": ""}, {"phone": ""}])
    def test_blank_required_field_is_422(self, manager_client, overrides):
        assert manager_client.post("/manager/customers", json=self.payload(**overrides)).status_code == 422

    @pytest.mark.parametrize("missing", ["company_name", "phone"])
    def test_missing_required_field_is_422(self, manager_client, missing):
        body = self.payload()
        del body[missing]
        assert manager_client.post("/manager/customers", json=body).status_code == 422

    def test_database_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.create_customer", raiser(api_error("duplicate")))
        assert manager_client.post("/manager/customers", json=self.payload()).status_code == 400

    def test_unexpected_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.create_customer", raiser(RuntimeError()))
        assert manager_client.post("/manager/customers", json=self.payload()).status_code == 500


# ---- PATCH /manager/update-driver/{id} -------------------------------------------------------

class TestUpdateDriver:
    def test_updates_driver(self, manager_client, monkeypatch):
        driver_id = uuid4()
        fake = MagicMock(side_effect=lambda db, did, p: UpdateDriverResponse(
            driver_id=UUID(did), message="Driver infomration updated successfully", status="SUCCESS"
        ))
        monkeypatch.setattr(f"{API}.update_driver_info", fake)

        res = manager_client.patch(f"/manager/update-driver/{driver_id}", json={"truck_identifier": "TRUCK-9"})

        assert res.status_code == 200
        assert res.json()["status"] == "SUCCESS"
        assert res.json()["driver_id"] == str(driver_id)
        _, did, payload = fake.call_args.args
        assert did == str(driver_id)
        assert payload.truck_identifier == "TRUCK-9"
        assert payload.phone_number is None

    def test_invalid_id_is_422(self, manager_client):
        assert manager_client.patch("/manager/update-driver/abc", json={}).status_code == 422

    def test_database_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.update_driver_info", raiser(api_error()))
        assert manager_client.patch(f"/manager/update-driver/{uuid4()}", json={}).status_code == 400

    def test_unexpected_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.update_driver_info", raiser(RuntimeError()))
        assert manager_client.patch(f"/manager/update-driver/{uuid4()}", json={}).status_code == 500


# ---- DELETE /manager/delete-driver/{id} ------------------------------------------------------

class TestDeleteDriver:
    def test_deletes_driver(self, manager_client, monkeypatch):
        driver_id = uuid4()
        fake = MagicMock(return_value=UpdateDriverResponse(driver_id=driver_id, message="Removed", status="SUCCESS"))
        monkeypatch.setattr(f"{API}.delete_driver_from_manager", fake)

        res = manager_client.delete(f"/manager/delete-driver/{driver_id}")

        assert res.status_code == 200
        assert res.json()["status"] == "SUCCESS"
        assert fake.call_args.args[1] == str(driver_id)

    def test_driver_with_work_in_progress_reports_failure(self, manager_client, monkeypatch):
        driver_id = uuid4()
        monkeypatch.setattr(f"{API}.delete_driver_from_manager", lambda db, did: UpdateDriverResponse(
            driver_id=driver_id, message="Failed to remove driver. This driver still has work that is in progress.",
        ))
        res = manager_client.delete(f"/manager/delete-driver/{driver_id}")
        assert res.status_code == 200
        assert res.json()["status"] == "FAILED"

    def test_invalid_id_is_422(self, manager_client):
        assert manager_client.delete("/manager/delete-driver/abc").status_code == 422

    def test_database_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.delete_driver_from_manager", raiser(api_error()))
        assert manager_client.delete(f"/manager/delete-driver/{uuid4()}").status_code == 400

    def test_unexpected_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.delete_driver_from_manager", raiser(RuntimeError()))
        assert manager_client.delete(f"/manager/delete-driver/{uuid4()}").status_code == 500


# ---- PATCH /manager/change-password ----------------------------------------------------------

class TestChangePassword:
    def test_missing_password_is_422(self, manager_client):
        assert manager_client.patch("/manager/change-password").status_code == 422

    def test_changes_password(self, manager_client, db, monkeypatch):
        monkeypatch.setattr(f"{API}.get_manager_by_id", lambda db, mid: manager_row())
        res = manager_client.patch("/manager/change-password", params={"new_password": "n3w-Secret!"})
        assert res.status_code == 200
        db.auth.update_user.assert_called_once_with(attributes={"password": "n3w-Secret!"})


# ---- GET /manager/issues ----------------------------------------------------------------------------

class TestGetIssues:
    def test_returns_issues(self, manager_client, monkeypatch):
        fake = MagicMock(return_value=[issue_row()])
        monkeypatch.setattr(f"{API}.get_issues_by_manager_id", fake)

        res = manager_client.get("/manager/issues")

        assert res.status_code == 200
        body = res.json()
        assert body[0]["reason"] == "reporting"
        assert body[0]["status"] == "OPEN"
        assert body[0]["additional_details"] == "issue"
        assert fake.call_args.args[1] == str(MANAGER_ID)

    def test_database_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.get_issues_by_manager_id", raiser(api_error()))
        assert manager_client.get("/manager/issues").status_code == 400

    def test_unexpected_error(self, manager_client, monkeypatch):
        monkeypatch.setattr(f"{API}.get_issues_by_manager_id", raiser(RuntimeError("x")))
        assert manager_client.get("/manager/issues").status_code == 500
