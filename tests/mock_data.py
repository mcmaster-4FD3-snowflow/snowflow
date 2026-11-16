from unittest.mock import MagicMock
from uuid import uuid4
from datetime import datetime, timezone

# Names for every ID in the seed, so tests can refer to them by name
MANAGER_ID         = "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0"
DRIVER_1           = "824d2bac-348e-462a-9e72-268a13301046"  # active, mid-shift on ROUTE_1
DRIVER_2           = "65f78fae-bce5-41db-b104-3dc2f00fe7ea"  # active, no route yet
DRIVER_3           = "f2f6a91a-0505-4891-ad22-5a11f36728da"  # active, no route yet
DRIVER_4           = "78fd9962-3931-4756-859f-33fd2b13cf7b"  # inactive, still has ROUTE_4
ROUTE_1            = "218d5f16-0f99-4b58-bb9c-a34d24f45727"  # driver 1's active route
ROUTE_4            = "7b8aa531-6083-42f2-a7a7-f475673e51c1"  # inactive driver 4's active route
ROUTE_1_STOP_1     = "04a521da-2136-466e-ae2e-28fabadd65cc"
ROUTE_1_STOP_2     = "dfb245df-f10d-470c-bc8b-23b6ee13a6fc"
ROUTE_1_STOP_3     = "c687f9bf-e887-4d82-b86d-f8cf5033459c"
ROUTE_1_STOP_4     = "c687f9bf-r324-56y7-b354-g8cj4354353c"
ROUTE_4_STOP_1     = "96e19c69-104a-4f12-a720-f27ebea74ece"
JOB_DONE           = "01f1e484-e698-49c7-b5d1-b03aa3142c9b"  # lot 1 on ROUTE_1, finished
JOB_IN_PROGRESS    = "486bac20-2a06-4a96-a5a8-ffe0806ef70b"  # lot 2 on ROUTE_1, being cleared
JOB_ROUTE_1_TODO   = "e2085de1-0027-491f-b760-d9b34ef2b4ca"  # unstarted on ROUTE_1
JOB_ROUTE_1_TODO_2 = "e2085de1-1321-465k-m132-d9b34ef2b4ca"  # also unstarted on ROUTE_1
JOB_ROUTE_4        = "ae9f4e41-2930-429c-b903-aa171474ff95"  # unstarted on ROUTE_4
JOB_NEW            = "8cbb7fe8-12d4-4287-9530-96914f2d8bed"  # new emergency job
JOB_STRANDED       = "3b1d6c2e-8f4a-4e7b-9c5d-2a6e8f0b1c3d"  # DISPATCHED, but its route was cancelled
CUSTOMER_1         = "08cc1d7e-e725-4913-abd7-74267483ae12"

raw_db_seed = {
    # Customer under manager
    "Customer": [
         {"id": CUSTOMER_1, "company_name": "test company","contact_name": "John Smith", "email" : "test@tester.com", "phone": "888-888-8888", "created_at": datetime.now(timezone.utc).isoformat(), "manager_id": MANAGER_ID},
    ],
    # 1. Active drivers under the manager
    "Driver": [
        {"id": DRIVER_1, "is_active": True, "manager_id": MANAGER_ID},
        {"id": DRIVER_2, "is_active": True, "manager_id": MANAGER_ID},
        {"id": DRIVER_3, "is_active": True, "manager_id": MANAGER_ID},
        {"id": DRIVER_4, "is_active": False, "manager_id": MANAGER_ID},
    ],
    
    # 2. Existing Route with a 3-stop sequence
    "Route": [
        {
            "id": ROUTE_1,
            "driver_id": DRIVER_1,
            "status": "ACTIVE",
            "total_duration_sec": 1800,
            "start_latitude": 45.0,
            "start_longitude": -75.0,
            "overview_polyline": "encoded_polyline_xyz",
            "Route_Stop": [
                {
                    "id": ROUTE_1_STOP_1,
                    "route_id": ROUTE_1,
                    "job_id": JOB_DONE,
                    "sequence_order": 1,
                    "status": "COMPLETED",
                    "Job": {
                        "id": JOB_DONE,
                        "Location": {"latitude": 45.01, "longitude": -75.01, "priority": 1}
                    }
                },
                {
                    "id": ROUTE_1_STOP_2,
                    "route_id": ROUTE_1,
                    "job_id": JOB_IN_PROGRESS,
                    "sequence_order": 2,
                    "status": "IN_PROGRESS",
                    "Job": {
                        "id": JOB_IN_PROGRESS,
                        "Location": {"latitude": 45.02, "longitude": -75.02, "priority": 1}
                    }
                },
                {
                    "id": ROUTE_1_STOP_3,
                    "route_id": ROUTE_1,
                    "job_id": JOB_ROUTE_1_TODO,
                    "sequence_order": 3,
                    "status": "PENDING",
                    "Job": {
                        "id": JOB_ROUTE_1_TODO,
                        "Location": {"latitude": 45.03, "longitude": -75.03, "priority": 1}
                    }
                },
                {
                    "id": ROUTE_1_STOP_4,
                    "route_id": ROUTE_1,
                    "job_id": JOB_ROUTE_1_TODO_2,
                    "sequence_order": 3,
                    "status": "PENDING",
                    "Job": {
                        "id": JOB_ROUTE_1_TODO_2,
                        "Location": {"latitude": 45.04, "longitude": -75.04, "priority": 1}
                    }
                }
            ],
        }, {
                    "id": ROUTE_4,
                    "driver_id": DRIVER_4,
                    "status": "ACTIVE",
                    "total_duration_sec": 1800,
                    "start_latitude": 45.0,
                    "start_longitude": -75.0,
                    "overview_polyline": "encoded_polyline_xyz",
                    "Route_Stop": [
                        {
                            "id": ROUTE_4_STOP_1,
                            "route_id": ROUTE_4,
                            "job_id": JOB_ROUTE_4,
                            "sequence_order": 1,
                            "status": "EN_ROUTE",
                            "Job": {
                                "id": JOB_ROUTE_4,
                                "Location": {"latitude": 45.01, "longitude": -75.01, "priority": 1}
                            }
                        }
                    ]
        },
    ],
    
    # 3. Complete Job table (Includes both existing route jobs and new PENDING jobs)
    "Job": [
        # Existing job 1 (Completed)
        {
            "id": JOB_DONE,
            "status": "COMPLETED",
            "Location": {
                "latitude": 45.01,
                "longitude": -75.01,
                "priority": 1,
                "manager_id": MANAGER_ID,
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        # Existing job 2 (In Progress - acts as the starting coordinate for driver_1)
        {
            "id": JOB_IN_PROGRESS,
            "status": "DISPATCHED",
            "Location": {
                "latitude": 45.02,
                "longitude": -75.02,
                "priority": 1,
                "manager_id": MANAGER_ID,
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        # Existing job 3 (Pending stop on active route)
        {
            "id": JOB_ROUTE_1_TODO,
            "status": "DISPATCHED",
            "Location": {
                "latitude": 45.03,
                "longitude": -75.03,
                "priority": 1,
                "manager_id": MANAGER_ID,
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        # New PENDING jobs to be planned by the solver
        {
            "id": JOB_ROUTE_4,
            "status": "DISPATCHED",
            "Location": {
                "latitude": 45.20,
                "longitude": -75.20,
                "priority": 2,  # High priority
                "manager_id": MANAGER_ID,
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        {
            "id": JOB_NEW,
            "status": "PENDING",
            "Location": {
                "latitude": 45.30,
                "longitude": -75.30,
                "priority": 3,  # Emergency priority
                "manager_id": MANAGER_ID,
            },
            "Route_Stop": [],
        },
        # Stranded: still DISPATCHED, but the only route it was on got cancelled
        # (e.g. its driver was deleted). It still needs doing, so dispatch must plan it again.
        {
            "id": JOB_STRANDED,
            "status": "DISPATCHED",
            "Location": {
                "latitude": 45.05,
                "longitude": -75.05,
                "priority": 1,
                "manager_id": MANAGER_ID,
            },
            "Route_Stop": [{"Route": {"status": "CANCELLED"}}],
        },
    ],
    
    # 4. Route_Stop raw table records
    "Route_Stop": [
        {"id": ROUTE_1_STOP_1, "route_id": ROUTE_1, "job_id": JOB_DONE, "sequence_order": 1, "status": "CLEARED"},
        {"id": ROUTE_1_STOP_2, "route_id": ROUTE_1, "job_id": JOB_IN_PROGRESS, "sequence_order": 2, "status": "IN_PROGRESS"},
        {"id": ROUTE_1_STOP_3, "route_id": ROUTE_1, "job_id": JOB_ROUTE_1_TODO, "sequence_order": 3, "status": "PENDING"},
        {"id": ROUTE_4_STOP_1, "route_id": ROUTE_4, "job_id": JOB_ROUTE_4, "sequence_order": 1, "status": "EN_ROUTE" }
    ],
}

mock_table_builders = {}

def create_mock_query_builder(table_name):
    if table_name in mock_table_builders:
        return mock_table_builders[table_name]
    builder = MagicMock()
    # Chain methods must return the builder so they don't break the chain

    builder.select.return_value = builder
    builder.eq.return_value = builder
    builder.filter.return_value = builder
    builder.order.return_value = builder
    builder.in_.return_value = builder 
    builder.insert.return_value = builder
    builder.update.return_value = builder
    builder.delete.return_value = builder

    mock_table_builders[table_name] = builder

    # The query currently being built on this table, so execute() can answer like Supabase does.
    current = {"action": "select", "data": None}

    def mock_insert(data, *args, **kwargs):
        print(f" BRANCH DETECTED: INSERT on table [{table_name}]")
        current["action"], current["data"] = "insert", data
        return builder

    def mock_update(*args, **kwargs):
        print(f" BRANCH DETECTED: UPDATE on table [{table_name}]")
        current["action"], current["data"] = "update", None
        return builder

    def mock_delete(*args, **kwargs):
        print(f" BRANCH DETECTED: DELETE on table [{table_name}]")
        current["action"], current["data"] = "delete", None
        return builder

    def mock_select(*args, **kwargs):
        print(f" BRANCH DETECTED: SELECT on table [{table_name}]")
        current["action"], current["data"] = "select", None
        return builder

    builder.insert.side_effect = mock_insert
    builder.update.side_effect = mock_update
    builder.select.side_effect = mock_select
    builder.delete.side_effect = mock_delete
    mock_table_builders[table_name] = builder

    # Finally, .execute().data answers like Supabase:
    #   select -> your raw seed slice
    #   insert -> the inserted row(s), each with a newly generated id (kept in builder.new_ids)
    #   update / delete -> no rows
    builder.new_ids = []

    def mock_execute():
        if current["action"] == "insert":
            rows = current["data"] if isinstance(current["data"], list) else [current["data"]]
            created = [{"id": str(uuid4()), **row} for row in rows]
            builder.new_ids.extend(row["id"] for row in created)
            return MagicMock(data=created)
        if current["action"] == "select":
            return MagicMock(data=raw_db_seed.get(table_name, []))
        return MagicMock(data=[])

    builder.execute.side_effect = mock_execute
    return builder

