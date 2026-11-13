"""Optimizer tests: the OR-Tools VRP solver and the Google Routes API wrappers.

solve_vrp runs for real on small hand-built matrices. The Google calls are tested with
requests.post patched out, so no network access or API key is needed.
"""

from collections import Counter
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.optimizer import distance
from app.optimizer.solver import solve_vrp

SERVICE = 900  # solve_vrp's default service time per stop


def job_nodes(routes) -> list[int]:
    """Every node visited across all routes, without depot/start bookends."""
    return [node for r in routes.values() for node in r["stops"][1:-1]]


# ---- solve_vrp -------------------------------------------------------------------------------

class TestSolveVrp:
    def test_single_vehicle_visits_every_job_once(self):
        matrix = [
            [0, 100, 200, 300],
            [100, 0, 100, 200],
            [200, 100, 0, 100],
            [300, 200, 100, 0],
        ]
        routes = solve_vrp(matrix, num_vehicles=1)

        assert set(routes) == {0}
        stops = routes[0]["stops"]
        assert stops[0] == 0 and stops[-1] == 0
        assert sorted(stops[1:-1]) == [1, 2, 3]

    def test_duration_is_travel_plus_service_time(self):
        matrix = [[0, 100], [100, 0]]
        routes = solve_vrp(matrix, num_vehicles=1)
        # depot -> job (100 travel + 900 service) -> depot (100 travel, no service at the depot)
        assert routes[0] == {"stops": [0, 1, 0], "duration_sec": 100 + SERVICE + 100}

    def test_custom_service_time(self):
        routes = solve_vrp([[0, 100], [100, 0]], num_vehicles=1, service_time_sec=60)
        assert routes[0]["duration_sec"] == 260

    def test_every_job_assigned_exactly_once_across_vehicles(self):
        n = 7
        matrix = [[abs(i - j) * 60 for j in range(n)] for i in range(n)]
        routes = solve_vrp(matrix, num_vehicles=3)

        assert set(routes) == {0, 1, 2}
        assert Counter(job_nodes(routes)) == Counter(range(1, n))
        for r in routes.values():
            assert r["stops"][0] == 0 and r["stops"][-1] == 0

    def test_idle_vehicle_gets_empty_route(self):
        routes = solve_vrp([[0, 100], [100, 0]], num_vehicles=2)
        assert sorted(len(r["stops"]) for r in routes.values()) == [2, 3]
        idle = next(r for r in routes.values() if len(r["stops"]) == 2)
        assert idle == {"stops": [0, 0], "duration_sec": 0}

    def test_work_is_split_between_clusters(self):
        # Depot in the middle; jobs 1,2 close together on one side, 3,4 on the other.
        # Splitting the clusters across the two drivers is both shortest and best balanced.
        matrix = [
            [0, 600, 600, 600, 600],
            [600, 0, 60, 1200, 1200],
            [600, 60, 0, 1200, 1200],
            [600, 1200, 1200, 0, 60],
            [600, 1200, 1200, 60, 0],
        ]
        routes = solve_vrp(matrix, num_vehicles=2)
        clusters = sorted(sorted(r["stops"][1:-1]) for r in routes.values())
        assert clusters == [[1, 2], [3, 4]]

    def test_workload_is_balanced(self):
        # Four identical, equidistant jobs: the span cost should give each driver two.
        matrix = [[0 if i == j else 300 for j in range(5)] for i in range(5)]
        routes = solve_vrp(matrix, num_vehicles=2)
        assert sorted(len(r["stops"]) - 2 for r in routes.values()) == [2, 2]

    # Job 1 is the obvious first stop by travel time (depot->1 is 100s, depot->2 is 500s).
    PRIORITY_MATRIX = [
        [0, 100, 500],
        [100, 0, 100],
        [100, 100, 0],
    ]

    def test_without_priorities_shortest_order_wins(self):
        routes = solve_vrp(self.PRIORITY_MATRIX, num_vehicles=1)
        assert routes[0]["stops"] == [0, 1, 2, 0]

    def test_emergency_job_is_visited_first(self):
        routes = solve_vrp(self.PRIORITY_MATRIX, num_vehicles=1, priorities=[0, 1, 3])
        assert routes[0]["stops"] == [0, 2, 1, 0]

    def test_equal_priorities_do_not_change_order(self):
        routes = solve_vrp(self.PRIORITY_MATRIX, num_vehicles=1, priorities=[0, 2, 2])
        assert routes[0]["stops"] == [0, 1, 2, 0]

    def test_unknown_priority_treated_as_standard(self):
        routes = solve_vrp(self.PRIORITY_MATRIX, num_vehicles=1, priorities=[0, 1, 99])
        assert routes[0]["stops"] == [0, 1, 2, 0]

    def test_vehicle_sets_out_from_its_start_node(self):
        # Node 1 is where a driver already on the road is; node 2 is a job.
        matrix = [
            [0, 400, 300],
            [400, 0, 200],
            [300, 200, 0],
        ]
        routes = solve_vrp(matrix, num_vehicles=1, starts=[1])
        # No service time at the start node; ends back at the depot.
        assert routes[0] == {"stops": [1, 2, 0], "duration_sec": 200 + SERVICE + 300}

    def test_mixed_starts(self):
        # Vehicle 0 is at the depot, vehicle 1 is out at node 1. Jobs 2 and 3.
        matrix = [
            [0, 500, 100, 500],
            [500, 0, 500, 100],
            [100, 500, 0, 500],
            [500, 100, 500, 0],
        ]
        routes = solve_vrp(matrix, num_vehicles=2, starts=[0, 1])
        assert routes[0]["stops"][0] == 0
        assert routes[1]["stops"][0] == 1
        assert all(r["stops"][-1] == 0 for r in routes.values())
        assert sorted(job_nodes(routes)) == [2, 3]
        assert 1 not in job_nodes(routes)  # start node is never visited as a job

    def test_infeasible_shift_returns_none(self):
        # A single stop needs 900s of service but the shift is capped at 100s.
        assert solve_vrp([[0, 10], [10, 0]], num_vehicles=1, max_shift_sec=100) is None


# ---- get_duration_matrix ---------------------------------------------------------------------

def fake_response(status=200, json=None, text=""):
    return SimpleNamespace(status_code=status, json=lambda: json, text=text)


@pytest.fixture
def post(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(distance.requests, "post", mock)
    return mock


class TestGetDurationMatrix:
    LOCATIONS = [{"lat": 43.0, "lng": -79.0}, {"lat": 43.1, "lng": -79.1}]

    def test_builds_matrix_from_response(self, post):
        post.return_value = fake_response(json=[
            {"originIndex": 0, "destinationIndex": 0, "duration": "0s", "condition": "ROUTE_EXISTS"},
            {"originIndex": 0, "destinationIndex": 1, "duration": "421s", "condition": "ROUTE_EXISTS"},
            {"originIndex": 1, "destinationIndex": 0, "duration": "398s", "condition": "ROUTE_EXISTS"},
            {"originIndex": 1, "destinationIndex": 1, "duration": "0s", "condition": "ROUTE_EXISTS"},
        ])
        assert distance.get_duration_matrix(self.LOCATIONS, "key") == [[0, 421], [398, 0]]

    def test_elements_may_arrive_in_any_order(self, post):
        post.return_value = fake_response(json=[
            {"originIndex": 1, "destinationIndex": 0, "duration": "5s", "condition": "ROUTE_EXISTS"},
            {"originIndex": 0, "destinationIndex": 1, "duration": "7s", "condition": "ROUTE_EXISTS"},
        ])
        assert distance.get_duration_matrix(self.LOCATIONS, "key") == [[0, 7], [5, 0]]

    @pytest.mark.parametrize("element", [
        {"originIndex": 0, "destinationIndex": 1, "condition": "ROUTE_NOT_FOUND"},
        {"originIndex": 0, "destinationIndex": 1, "condition": "ROUTE_EXISTS"},  # no duration
        {"originIndex": 0, "destinationIndex": 1, "duration": "50s"},             # no condition
    ], ids=["no-route", "missing-duration", "missing-condition"])
    def test_unreachable_pairs_get_huge_cost(self, post, element):
        post.return_value = fake_response(json=[element])
        assert distance.get_duration_matrix(self.LOCATIONS, "key")[0][1] == 999999

    def test_sends_every_location_as_origin_and_destination(self, post):
        post.return_value = fake_response(json=[])
        distance.get_duration_matrix(self.LOCATIONS, "secret-key")

        url = post.call_args.args[0]
        headers = post.call_args.kwargs["headers"]
        body = post.call_args.kwargs["json"]
        assert url.endswith("computeRouteMatrix")
        assert headers["X-Goog-Api-Key"] == "secret-key"
        assert "duration" in headers["X-Goog-FieldMask"]
        expected = [
            {"waypoint": {"location": {"latLng": {"latitude": 43.0, "longitude": -79.0}}}},
            {"waypoint": {"location": {"latLng": {"latitude": 43.1, "longitude": -79.1}}}},
        ]
        assert body["origins"] == expected
        assert body["destinations"] == expected
        assert body["travelMode"] == "DRIVE"

    def test_api_error_raises(self, post):
        post.return_value = fake_response(status=403, text="API key invalid")
        with pytest.raises(RuntimeError, match=r"Matrix API failed \[403\]: API key invalid"):
            distance.get_duration_matrix(self.LOCATIONS, "bad")


# ---- get_route_polyline ----------------------------------------------------------------------

class TestGetRoutePolyline:
    def ok(self, polyline="_p~iF~ps|U_ulLnnqC"):
        return fake_response(json={"routes": [{"polyline": {"encodedPolyline": polyline}}]})

    def test_returns_encoded_polyline(self, post):
        post.return_value = self.ok("abc")
        assert distance.get_route_polyline([(43.0, -79.0), (43.1, -79.1)], "key") == "abc"

    def test_first_and_last_points_are_origin_and_destination(self, post):
        post.return_value = self.ok()
        coords = [(43.0, -79.0), (43.1, -79.1), (43.2, -79.2), (43.0, -79.0)]
        distance.get_route_polyline(coords, "secret-key")

        body = post.call_args.kwargs["json"]
        assert body["origin"] == {"location": {"latLng": {"latitude": 43.0, "longitude": -79.0}}}
        assert body["destination"] == {"location": {"latLng": {"latitude": 43.0, "longitude": -79.0}}}
        assert [p["location"]["latLng"]["latitude"] for p in body["intermediates"]] == [43.1, 43.2]
        assert body["polylineEncoding"] == "ENCODED_POLYLINE"
        assert post.call_args.kwargs["headers"]["X-Goog-Api-Key"] == "secret-key"
        assert post.call_args.args[0].endswith("computeRoutes")

    def test_two_points_have_no_intermediates(self, post):
        post.return_value = self.ok()
        distance.get_route_polyline([(43.0, -79.0), (43.1, -79.1)], "key")
        assert post.call_args.kwargs["json"]["intermediates"] == []

    def test_api_error_raises(self, post):
        post.return_value = fake_response(status=500, text="backend error")
        with pytest.raises(RuntimeError, match="Directions API failed: backend error"):
            distance.get_route_polyline([(43.0, -79.0), (43.1, -79.1)], "key")
