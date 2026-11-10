"""Dispatch tests"""
from app.schemas.dispatch import DispatchRouteSummary, DispatchRunRequest, DispatchRunResponse
from app.services.dispatch import _point, run_dispatch, _close_route_if_done
from unittest.mock import MagicMock
from tests.test_data import mock_table_builders, create_mock_query_builder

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
                "stops": [0, 1, 2, 0],
                "duration_sec": 4500
            },
            1: {
                "stops": [0, 3, 4, 0],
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
  mocker.patch("app.services.dispatch._close_route_if_done")  # Mock the private helper

  # 3. Build a dummy request payload
  payload = DispatchRunRequest(depot_latitude=43.2609, depot_longitude=-79.9192)

  # 4. Run the function!
  # (Note: You'll want to mock out the other table queries like Job and Route if they execute,
  # but this shows the overall wrapping structure)
  response = run_dispatch(mock_db, payload, manager_id="64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0")

  # 5. Assertions
  route_builder = mock_table_builders.get("Route")
  stop_builder = mock_table_builders.get("Route_Stop")
  driver_builder = mock_table_builders.get("Driver")
  job_builder = mock_table_builders.get("Job")
  assert response.status == "SUCCESS"
  assert response.routes_generated == 2
  assert response.routes != None
  driver_builder.select.assert_called_once()
  route_builder.insert.assert_called() 
  stop_builder.insert.assert_called()   
  job_builder.update.assert_called_once()
