"""Weather trigger tests: Supabase, Open-Meteo and push are faked, so these run offline."""

import httpx
import pytest

from app.services import weather
from tests.conftest import MANAGER_ID, location_row

M1 = str(MANAGER_ID)


class FakeQuery:
    def __init__(self, db, table):
        self.db = db
        self.table = table
        self.rows = None

    def select(self, *_):
        return self

    def in_(self, *_):
        return self

    def insert(self, rows):
        self.rows = rows
        return self

    def execute(self):
        if self.rows is not None:
            self.db.inserted.extend(self.rows)
            data = [{"id": f"job-{i}", **row} for i, row in enumerate(self.rows)]
        elif self.table == "Job":
            data = self.db.open_jobs
        else:
            data = self.db.locations
        return type("Result", (), {"data": data})()


class FakeDB:
    def __init__(self, locations, open_jobs=()):
        self.locations = list(locations)
        self.open_jobs = [{"location_id": loc_id} for loc_id in open_jobs]
        self.inserted = []

    def table(self, name):
        return FakeQuery(self, name)


def location(loc_id, **overrides):
    """conftest's location_row with a short readable id; threshold_cm is left out unless given, like a row without one."""
    return location_row(id=loc_id, name=loc_id, **overrides)


@pytest.fixture
def open_meteo(monkeypatch):
    """Fake Open-Meteo: set .snowfall to one hourly series per location; .calls records request params."""

    class FakeClient:
        snowfall = []
        calls = []
        fail = False

        def __init__(self, *_, **__):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def get(self, url, params):
            FakeClient.calls.append(params)
            if FakeClient.fail:
                raise httpx.ConnectError("down")
            body = [{"hourly": {"snowfall": series}} for series in FakeClient.snowfall]
            return httpx.Response(200, json=body[0] if len(body) == 1 else body, request=httpx.Request("GET", url))

    FakeClient.calls = []
    monkeypatch.setattr(weather.httpx, "Client", FakeClient)
    return FakeClient


@pytest.fixture
def pushes(monkeypatch):
    sent = []
    monkeypatch.setattr(weather, "notify_manager", lambda manager_id, title, body, data: sent.append((manager_id, title, body, data)))
    return sent


def test_creates_job_when_snowfall_reaches_threshold(open_meteo, pushes):
    db = FakeDB([location("a", threshold_cm=3)])
    open_meteo.snowfall = [[1.0, 1.5, 0.5]]  # 3.0 cm

    assert weather.evaluate_weather_triggers(db) == ["job-0"]
    assert db.inserted == [{"location_id": "a", "status": "PENDING", "triggered_by": "SNOWFALL_THRESHOLD", "trigger_depth_cm": 3.0}]
    assert pushes == [(M1, "Snow alert", "1 new clearing job ready for dispatch", {"type": "new_jobs", "count": "1"})]


def test_no_job_below_threshold(open_meteo, pushes):
    db = FakeDB([location("a", threshold_cm=3)])
    open_meteo.snowfall = [[1.0, 1.9]]

    assert weather.evaluate_weather_triggers(db) == []
    assert db.inserted == []
    assert pushes == []


def test_default_threshold_is_5cm(open_meteo, pushes):
    db = FakeDB([location("under"), location("at")])
    open_meteo.snowfall = [[4.9], [5.0]]

    weather.evaluate_weather_triggers(db)

    assert [row["location_id"] for row in db.inserted] == ["at"]


def test_skips_locations_with_open_jobs(open_meteo, pushes):
    db = FakeDB([location("busy"), location("free", latitude=44.0, longitude=-80.0)], open_jobs=["busy"])
    open_meteo.snowfall = [[10.0]]

    weather.evaluate_weather_triggers(db)

    assert open_meteo.calls[0]["latitude"] == "44.0"
    assert [row["location_id"] for row in db.inserted] == ["free"]


def test_nothing_to_check_skips_open_meteo(open_meteo, pushes):
    db = FakeDB([location("busy")], open_jobs=["busy"])

    assert weather.evaluate_weather_triggers(db) == []
    assert open_meteo.calls == []


def test_open_meteo_failure_creates_no_jobs(open_meteo, pushes):
    db = FakeDB([location("a")])
    open_meteo.fail = True

    assert weather.evaluate_weather_triggers(db) == []
    assert db.inserted == []


def test_one_push_per_manager_with_job_count(open_meteo, pushes):
    db = FakeDB([location("a", manager_id=M1), location("b", manager_id=M1), location("c", manager_id="m2"), location("d", manager_id=None)])
    open_meteo.snowfall = [[6.0], [7.0], [8.0], [9.0]]

    weather.evaluate_weather_triggers(db)

    assert len(db.inserted) == 4
    assert sorted((m, body) for m, _, body, _ in pushes) == [
        (M1, "2 new clearing jobs ready for dispatch"),
        ("m2", "1 new clearing job ready for dispatch"),
    ]

def test_get_snowfall_sums_hourly_series_per_location(open_meteo):
    open_meteo.snowfall = [[0.1, 0.2, 0.3], [], [2.0]]

    result = weather.get_snowfall_for_locations([location("a"), location("b"), location("c")], past_hours=6, forecast_hours=3)

    assert result == [0.6, 0, 2.0]
    params = open_meteo.calls[0]
    assert params["latitude"] == "43.2609,43.2609,43.2609"
    assert (params["hourly"], params["past_hours"], params["forecast_hours"]) == ("snowfall", 6, 3)
