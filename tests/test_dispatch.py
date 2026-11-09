"""Dispatch tests"""
from app.schemas.dispatch import DispatchRouteSummary, DispatchRunRequest, DispatchRunResponse
from app.services.dispatch import _point, run_dispatch, _close_route_if_done
from unittest.mock import MagicMock
from tests.test_data import raw_db_seed, create_mock_query_builder

def test_run_dispatch(mocker):
    # 1. Create the mock database client (passed directly as 'db')
  mock_db = MagicMock()
  mock_db.table.side_effect = create_mock_query_builder

  # 2. Mock out the heavy external math/map functions so they are 100% free & offline
  mocker.patch(
      "app.optimizer.distance.get_duration_matrix",
      return_value=[[0, 100], [100, 0]],  # Fake tiny matrix
  )
  mocker.patch(
      "app.optimizer.solver.solve_vrp",
      return_value=[
          {"stops": [5], "duration_sec": 300}
      ],  # Fake solver solution
  )
  mocker.patch(
      "app.optimizer.distance.get_route_polyline", return_value="fake_polyline_encoded"
  )
  mocker.patch("app.services.dispatch._close_route_if_done")  # Mock the private helper

  # 3. Build a dummy request payload
  payload = DispatchRunRequest(depot_latitude=43.2609, depot_longitude=-79.9192)

  # 4. Run the function!
  # (Note: You'll want to mock out the other table queries like Job and Route if they execute,
  # but this shows the overall wrapping structure)
  response = run_dispatch(mock_db, payload, manager_id="mgr_123")

  # 5. Assertions
  assert response.status == "SUCCESS"