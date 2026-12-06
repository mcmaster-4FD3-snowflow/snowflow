"""Driver endpoint tests (/driver/*). Services are patched where app.api.driver imports them."""

from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from postgrest.exceptions import APIError

from app.schemas.route import ActiveRouteResponse
from app.schemas.route_stop import RouteStop
from app.schemas.issue import Issue
from tests.conftest import (
    DRIVER_ID,
    driver_row,
    fake_table,
    job_row,
    job_with_location_row,
    route_stop_row,
    route_stop_with_location_row,
    issue_row,
)

API = "app.api.driver"


def api_error(message="boom") -> APIError:
    return APIError({"message": message, "code": "PGRST000", "details": None, "hint": None})


# ---- GET /driver ------------------------------------------------------------------------------

class TestGetDriver:
    def test_returns_profile_with_names_from_token(self, driver_client, monkeypatch):
        seen = {}

        def fake(db, driver_id):
            seen["id"] = driver_id
            return driver_row()

        monkeypatch.setattr(f"{API}.get_driver_row", fake)
        res = driver_client.get("/driver")

        assert res.status_code == 200
        body = res.json()
        assert body["id"] == str(DRIVER_ID)
        assert body["truck_identifier"] == "TRUCK-7"
        assert body["first_name"] == "Test"
        assert body["last_name"] == "Driver"
        assert seen["id"] == str(DRIVER_ID)

    def test_not_found(self, driver_client, monkeypatch):
        monkeypatch.setattr(f"{API}.get_driver_row", lambda db, driver_id: None)
        res = driver_client.get("/driver")
        assert res.status_code == 404
        assert res.json()["detail"] == "Driver not found for this user"

    def test_database_error(self, driver_client, monkeypatch):
        def fail(db, driver_id):
            raise api_error("permission denied")

        monkeypatch.setattr(f"{API}.get_driver_row", fail)
        res = driver_client.get("/driver")
        assert res.status_code == 400
        assert res.json()["detail"].startswith("Database error occurred")

    def test_unexpected_error(self, driver_client, monkeypatch):
        def fail(db, driver_id):
            raise RuntimeError("kaboom")

        monkeypatch.setattr(f"{API}.get_driver_row", fail)
        res = driver_client.get("/driver")
        assert res.status_code == 500
        assert "kaboom" in res.json()["detail"]


# ---- POST /driver/report-issue ---------------------------------------------------------------

class TestReportIssue:
    def payload(self, **overrides):
        return {"job_id": str(uuid4()), "reason": "Blocked driveway", "additional_details": "Car parked", **overrides}

    def test_inserts_issue_for_current_driver(self, driver_client, db):
        table = fake_table([])
        db.table.return_value = table
        payload = self.payload()

        res = driver_client.post("/driver/report-issue", json=payload)

        assert res.status_code == 200
        assert res.json()["status"] == "SUCCESS"
        assert res.json()["message"] == "Issue successfully reported"
        db.table.assert_called_once_with("Issue")
        table.insert.assert_called_once_with({
            "creator_id": str(DRIVER_ID),
            "job_id": payload["job_id"],
            "reason": payload["reason"],
            "additional_details": payload["additional_details"],
        })

    @pytest.mark.parametrize("missing", ["job_id", "reason", "additional_details"])
    def test_missing_field_is_422(self, driver_client, db, missing):
        payload = self.payload()
        del payload[missing]
        res = driver_client.post("/driver/report-issue", json=payload)
        assert res.status_code == 422
        db.table.assert_not_called()

    def test_invalid_job_id_is_422(self, driver_client, db):
        res = driver_client.post("/driver/report-issue", json=self.payload(job_id="not-a-uuid"))
        assert res.status_code == 422

    def test_database_error(self, driver_client, db, monkeypatch):
        fake = MagicMock(side_effect=api_error("fk violation"))
        monkeypatch.setattr(f"{API}.report_issue_for_job", fake)       
        res = driver_client.post("/driver/report-issue", json=self.payload())
        assert res.status_code == 400

    def test_unexpected_error(self, driver_client, db):
        db.table.return_value = fake_table(error=RuntimeError("down"))
        res = driver_client.post("/driver/report-issue", json=self.payload())
        assert res.status_code == 500


# ---- GET /driver/jobs/completed --------------------------------------------------------------

class TestCompletedJobs:
    def test_returns_completed_jobs_for_driver(self, driver_client, db):
        table = fake_table([job_row(status="COMPLETED"), job_row(status="COMPLETED")])
        db.table.return_value = table

        res = driver_client.get("/driver/jobs/completed")

        assert res.status_code == 200
        assert len(res.json()) == 2
        assert all(j["status"] == "COMPLETED" for j in res.json())
        db.table.assert_called_once_with("v_completed_jobs_by_user")
        table.eq.assert_called_once_with("driver_id", str(DRIVER_ID))

    def test_empty(self, driver_client, db):
        db.table.return_value = fake_table([])
        res = driver_client.get("/driver/jobs/completed")
        assert res.status_code == 200
        assert res.json() == []

    def test_database_error(self, driver_client, db):
        db.table.return_value = fake_table(error=api_error())
        assert driver_client.get("/driver/jobs/completed").status_code == 400

    def test_malformed_row_is_500(self, driver_client, db):
        db.table.return_value = fake_table([{"id": "nope"}])
        assert driver_client.get("/driver/jobs/completed").status_code == 500


# ---- GET /driver/route -----------------------------------------------------------------------

class TestActiveRoute:
    def test_returns_active_route(self, driver_client, monkeypatch):
        route = ActiveRouteResponse(
            route_id=uuid4(),
            total_duration_sec=1800,
            depot_latitude=43.26,
            depot_longitude=-79.91,
            overview_polyline="xyz",
            stops=[route_stop_with_location_row(sequence_order=1), route_stop_with_location_row(sequence_order=2)],
        )
        seen = {}

        def fake(db, driver_id):
            seen["id"] = driver_id
            return route

        monkeypatch.setattr(f"{API}.get_active_route_by_driver_id", fake)
        res = driver_client.get("/driver/route")

        assert res.status_code == 200
        body = res.json()
        assert body["route_id"] == str(route.route_id)
        assert [s["sequence_order"] for s in body["stops"]] == [1, 2]
        assert seen["id"] == DRIVER_ID

    def test_no_active_route_propagates_service_error(self, driver_client, monkeypatch):
        def fail(db, driver_id):
            raise HTTPException(status_code=404, detail="No active route.")

        monkeypatch.setattr(f"{API}.get_active_route_by_driver_id", fail)
        res = driver_client.get("/driver/route")
        assert res.status_code == 404


# ---- GET /driver/jobs ------------------------------------------------------------------------

class TestDriverJobs:
    def test_returns_jobs_with_locations(self, driver_client, monkeypatch):
        rows = [job_with_location_row(), job_with_location_row()]
        monkeypatch.setattr(f"{API}.get_jobs_by_driver_id", lambda db, driver_id: rows)

        res = driver_client.get("/driver/jobs")

        assert res.status_code == 200
        assert len(res.json()) == 2
        assert res.json()[0]["location"]["name"] == "Westdale Plaza"

    def test_database_error(self, driver_client, monkeypatch):
        def fail(db, driver_id):
            raise api_error()

        monkeypatch.setattr(f"{API}.get_jobs_by_driver_id", fail)
        assert driver_client.get("/driver/jobs").status_code == 400

    def test_unexpected_error(self, driver_client, monkeypatch):
        def fail(db, driver_id):
            raise ValueError("bad")

        monkeypatch.setattr(f"{API}.get_jobs_by_driver_id", fail)
        assert driver_client.get("/driver/jobs").status_code == 500


# ---- GET /driver/stops/completed -------------------------------------------------------------

class TestCompletedStops:
    def test_returns_completed_stops(self, driver_client, monkeypatch):
        rows = [route_stop_with_location_row(status="CLEARED")]
        monkeypatch.setattr(f"{API}.get_completed_stops_by_driver_id", lambda db, driver_id: rows)

        res = driver_client.get("/driver/stops/completed")

        assert res.status_code == 200
        assert res.json()[0]["status"] == "CLEARED"
        assert res.json()[0]["address"] == "1 Main St W, Hamilton, ON"

    def test_database_error(self, driver_client, monkeypatch):
        def fail(db, driver_id):
            raise api_error()

        monkeypatch.setattr(f"{API}.get_completed_stops_by_driver_id", fail)
        assert driver_client.get("/driver/stops/completed").status_code == 400


# ---- PATCH /driver/stops/{stop_id}/start -----------------------------------------------------

class TestStartStop:
    def test_starts_stop(self, driver_client, monkeypatch):
        stop_id = uuid4()
        seen = {}

        def fake(db, sid, driver_id):
            seen.update(stop_id=sid, driver_id=driver_id)
            return RouteStop.model_validate(route_stop_row(id=str(sid), status="IN_PROGRESS"))

        monkeypatch.setattr(f"{API}.start_stop", fake)
        res = driver_client.patch(f"/driver/stops/{stop_id}/start")

        assert res.status_code == 200
        assert res.json()["status"] == "IN_PROGRESS"
        assert seen == {"stop_id": stop_id, "driver_id": DRIVER_ID}

    def test_invalid_stop_id_is_422(self, driver_client):
        assert driver_client.patch("/driver/stops/not-a-uuid/start").status_code == 422

    @pytest.mark.parametrize("code", [404, 409])
    def test_service_errors_propagate(self, driver_client, monkeypatch, code):
        def fail(db, sid, driver_id):
            raise HTTPException(status_code=code, detail="nope")

        monkeypatch.setattr(f"{API}.start_stop", fail)
        assert driver_client.patch(f"/driver/stops/{uuid4()}/start").status_code == code


# ---- PATCH /driver/stops/{stop_id}/done ------------------------------------------------------

class TestCompleteStop:
    @pytest.fixture
    def complete(self, monkeypatch):
        calls = MagicMock(side_effect=lambda db, sid, driver_id, photo: RouteStop.model_validate(
            route_stop_row(id=str(sid), status="CLEARED", photo_url="https://cdn/photo.jpg" if photo else None)
        ))
        monkeypatch.setattr(f"{API}.complete_stop", calls)
        return calls

    def test_without_photo(self, driver_client, complete):
        stop_id = uuid4()
        res = driver_client.patch(f"/driver/stops/{stop_id}/done")

        assert res.status_code == 200
        assert res.json()["status"] == "CLEARED"
        assert res.json()["photo_url"] is None
        _, sid, driver_id, photo = complete.call_args.args
        assert (sid, driver_id, photo) == (stop_id, DRIVER_ID, None)

    def test_with_photo(self, driver_client, complete):
        res = driver_client.patch(
            f"/driver/stops/{uuid4()}/done",
            files={"photo": ("proof.jpg", b"\xff\xd8\xff-jpeg-bytes", "image/jpeg")},
        )

        assert res.status_code == 200
        assert res.json()["photo_url"] == "https://cdn/photo.jpg"
        photo = complete.call_args.args[3]
        assert photo == (b"\xff\xd8\xff-jpeg-bytes", "image/jpeg")

    def test_rejects_unsupported_photo_type(self, driver_client, complete):
        res = driver_client.patch(
            f"/driver/stops/{uuid4()}/done",
            files={"photo": ("notes.txt", b"hello", "text/plain")},
        )
        assert res.status_code == 415
        complete.assert_not_called()

    def test_rejects_empty_photo(self, driver_client, complete):
        res = driver_client.patch(
            f"/driver/stops/{uuid4()}/done",
            files={"photo": ("empty.png", b"", "image/png")},
        )
        assert res.status_code == 400
        complete.assert_not_called()

    def test_rejects_oversized_photo(self, driver_client, complete):
        res = driver_client.patch(
            f"/driver/stops/{uuid4()}/done",
            files={"photo": ("big.jpg", b"\0" * (10 * 1024 * 1024 + 1), "image/jpeg")},
        )
        assert res.status_code == 413
        complete.assert_not_called()

    def test_stop_not_started_is_409(self, driver_client, monkeypatch):
        def fail(db, sid, driver_id, photo):
            raise HTTPException(status_code=409, detail="start it first")

        monkeypatch.setattr(f"{API}.complete_stop", fail)
        assert driver_client.patch(f"/driver/stops/{uuid4()}/done").status_code == 409


# ---- PATCH /driver/change-password -----------------------------------------------------------

class TestChangePassword:
    def test_missing_password_is_422(self, driver_client):
        assert driver_client.patch("/driver/change-password").status_code == 422

    def test_changes_password(self, driver_client, db, monkeypatch):
        monkeypatch.setattr(f"{API}.get_driver_row", lambda db, driver_id: driver_row())
        res = driver_client.patch("/driver/change-password", params={"new_password": "n3w-Secret!"})
        assert res.status_code == 200
        db.auth.update_user.assert_called_once_with(attributes={"password": "n3w-Secret!"})
