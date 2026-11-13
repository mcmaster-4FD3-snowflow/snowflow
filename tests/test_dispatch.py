"""Dispatch tests"""
from app.schemas.dispatch import DispatchRouteSummary, DispatchRunRequest, DispatchRunResponse
from app.services.dispatch import _point, run_dispatch, _close_route_if_done
from unittest.mock import MagicMock
from tests.mock_data import mock_table_builders, create_mock_query_builder
from tests.mock_data import (
    MANAGER_ID, DRIVER_1, DRIVER_2, ROUTE_1, ROUTE_4,
    JOB_NEW, JOB_ROUTE_1_TODO, JOB_ROUTE_1_TODO_2, JOB_ROUTE_4, JOB_STRANDED,
)

def test_run_dispatch(mocker):
  mock_table_builders.clear()
    # 1. Create the mock database client (passed directly as 'db')
  mock_db = MagicMock()
  mock_db.table.side_effect = create_mock_query_builder

  # 2. Mock out the heavy external math/map functions so they are 100% free & offline
  mocker.patch(
      "app.services.dispatch.get_duration_matrix",
      return_value=[[0, 100], [100, 0]],  # Fake tiny matrix
  )
  mocker.patch(
      "app.services.dispatch.solve_vrp",
      return_value={
            0: {
                # Job nodes: 2 = new job, 3 = stranded job, 4 and 5 = driver 1's two unstarted lots,
                # 6 = driver 4's handed-off job. Every job node must be on some route, as with the real solver.
                "stops": [0, 1, 2, 6, 0],
                "duration_sec": 4500
            },
            1: {
                "stops": [0, 3, 4, 5, 0],
                "duration_sec": 3800
            },
            2: {
                "stops": [0, 0, 0, 0],
                "duration_sec": 3800
            }
      }
)
  mocker.patch(
      "app.services.dispatch.get_route_polyline", return_value="fake_polyline_encoded"
  )
  _close_route_if_done_mock = mocker.patch("app.services.dispatch._close_route_if_done")  # Mock the private helper

  # 3. Build a dummy request payload
  payload = DispatchRunRequest(depot_latitude=43.2609, depot_longitude=-79.9192)

  # 4. Run the function!
  # (Note: You'll want to mock out the other table queries like Job and Route if they execute,
  # but this shows the overall wrapping structure)
  response = run_dispatch(mock_db, payload, manager_id=MANAGER_ID)

  # 5. Assertions
  route_builder = mock_table_builders.get("Route")
  stop_builder = mock_table_builders.get("Route_Stop")
  driver_builder = mock_table_builders.get("Driver")
  job_builder = mock_table_builders.get("Job")

  # Overall result
  assert response.status == "SUCCESS"
  assert response.routes_generated == 2
  driver_builder.select.assert_called_once()

  # The queries only ask for live work. The mock can't apply these filters (Supabase does), so check
  # that dispatch asks for them: cancelled routes and cancelled/completed jobs are never fetched.
  assert ("manager_id", MANAGER_ID) in [c.args for c in driver_builder.eq.call_args_list]
  assert ("status", "ACTIVE") in [c.args for c in route_builder.eq.call_args_list]
  assert job_builder.in_.call_args_list[0].args == ("status", ["PENDING", "DISPATCHED"])
  assert ("Location.manager_id", MANAGER_ID) in [c.args for c in job_builder.eq.call_args_list]

  # Inactive driver 4: their unstarted stop is removed and their route is closed out
  assert stop_builder.delete.call_count == 2  # driver 4's route, then driver 1's (below)
  assert stop_builder.eq.call_args_list[0].args == ("route_id", ROUTE_4)
  assert stop_builder.in_.call_args_list[0].args == ("status", ["PENDING", "EN_ROUTE"])  # only unstarted stops
  closed_route = _close_route_if_done_mock.call_args.args[1]
  assert closed_route["id"] == ROUTE_4

  # Driver 1 (busy on lot 2): keeps ROUTE_1, which gets the new duration and map line
  assert route_builder.update.call_args_list[0].args[0] == {
      "total_duration_sec": 4500,
      "overview_polyline": "fake_polyline_encoded",
  }
  assert stop_builder.eq.call_args_list[1].args == ("route_id", ROUTE_1)  # its unstarted stops are replaced

  # Driver 2: one new route, created from the depot
  (new_route_call,) = route_builder.insert.call_args_list
  assert new_route_call.args[0] == {
      "driver_id": DRIVER_2,
      "status": "ACTIVE",
      "total_duration_sec": 3800,
      "start_latitude": 43.2609,
      "start_longitude": -79.9192,
      "overview_polyline": "fake_polyline_encoded",
  }

  # The stops written for each driver
  driver_1_stops, driver_2_stops = [c.args[0] for c in stop_builder.insert.call_args_list]
  assert driver_1_stops == [
      # Continue after lot 2; driver 1 is mid-lot, so nothing is EN_ROUTE yet
      {"route_id": ROUTE_1, "job_id": JOB_NEW, "sequence_order": 3, "status": "PENDING"},
      {"route_id": ROUTE_1, "job_id": JOB_ROUTE_4, "sequence_order": 4, "status": "PENDING"},
  ]
  (new_route_id,) = route_builder.new_ids  # the ID the database generated for driver 2's route
  assert driver_2_stops == [
      # Fresh route: numbering starts at 1 and the driver heads to the first stop
      # The stranded job (its old route was cancelled) is planned again onto an active driver
      {"route_id": new_route_id, "job_id": JOB_STRANDED, "sequence_order": 1, "status": "EN_ROUTE"},
      {"route_id": new_route_id, "job_id": JOB_ROUTE_1_TODO, "sequence_order": 2, "status": "PENDING"},
      {"route_id": new_route_id, "job_id": JOB_ROUTE_1_TODO_2, "sequence_order": 3, "status": "PENDING"},
  ]

  # Every planned job is marked DISPATCHED, and each one is on exactly one route
  (job_update,) = job_builder.update.call_args_list
  assert job_update.args[0] == {"status": "DISPATCHED"}
  dispatched_ids = job_builder.in_.call_args_list[-1].args[1]
  assigned = [stop["job_id"] for stop in driver_1_stops + driver_2_stops]
  assert sorted(assigned) == sorted(dispatched_ids)

  # What the manager gets back
  assert [(str(r.route_id), str(r.driver_id), r.stop_count, r.total_duration_sec) for r in response.routes] == [
      (ROUTE_1, DRIVER_1, 2, 4500),
      (new_route_id, DRIVER_2, 3, 3800),
  ]
