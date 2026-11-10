from unittest.mock import MagicMock
raw_db_seed = {
    # 1. Active drivers under the manager
    "Driver": [
        {"id": "824d2bac-348e-462a-9e72-268a13301046", "is_active": True, "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0"},
        {"id": "65f78fae-bce5-41db-b104-3dc2f00fe7ea", "is_active": True, "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0"},
        {"id": "f2f6a91a-0505-4891-ad22-5a11f36728da", "is_active": True, "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0"},
        {"id": "78fd9962-3931-4756-859f-33fd2b13cf7b", "is_active": False, "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0"},
    ],
    
    # 2. Existing Route with a 3-stop sequence
    "Route": [
        {
            "id": "218d5f16-0f99-4b58-bb9c-a34d24f45727",
            "driver_id": "824d2bac-348e-462a-9e72-268a13301046",
            "status": "ACTIVE",
            "total_duration_sec": 1800,
            "start_latitude": 45.0,
            "start_longitude": -75.0,
            "overview_polyline": "encoded_polyline_xyz",
            "Route_Stop": [
                {
                    "id": "04a521da-2136-466e-ae2e-28fabadd65cc",
                    "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727",
                    "job_id": "01f1e484-e698-49c7-b5d1-b03aa3142c9b",
                    "sequence_order": 1,
                    "status": "COMPLETED",
                    "Job": {
                        "id": "01f1e484-e698-49c7-b5d1-b03aa3142c9b",
                        "Location": {"latitude": 45.01, "longitude": -75.01, "priority": 1}
                    }
                },
                {
                    "id": "dfb245df-f10d-470c-bc8b-23b6ee13a6fc",
                    "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727",
                    "job_id": "486bac20-2a06-4a96-a5a8-ffe0806ef70b",
                    "sequence_order": 2,
                    "status": "IN_PROGRESS",
                    "Job": {
                        "id": "486bac20-2a06-4a96-a5a8-ffe0806ef70b",
                        "Location": {"latitude": 45.02, "longitude": -75.02, "priority": 1}
                    }
                },
                {
                    "id": "c687f9bf-e887-4d82-b86d-f8cf5033459c",
                    "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727",
                    "job_id": "e2085de1-0027-491f-b760-d9b34ef2b4ca",
                    "sequence_order": 3,
                    "status": "PENDING",
                    "Job": {
                        "id": "e2085de1-0027-491f-b760-d9b34ef2b4ca",
                        "Location": {"latitude": 45.03, "longitude": -75.03, "priority": 1}
                    }
                },
                {
                    "id": "c687f9bf-r324-56y7-b354-g8cj4354353c",
                    "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727",
                    "job_id": "e2085de1-1321-465k-m132-d9b34ef2b4ca",
                    "sequence_order": 3,
                    "status": "PENDING",
                    "Job": {
                        "id": "e2085de1-1321-465k-m132-d9b34ef2b4ca",
                        "Location": {"latitude": 45.04, "longitude": -75.04, "priority": 1}
                    }
                }
            ],
        }, {
                    "id": "7b8aa531-6083-42f2-a7a7-f475673e51c1",
                    "driver_id": "78fd9962-3931-4756-859f-33fd2b13cf7b",
                    "status": "ACTIVE",
                    "total_duration_sec": 1800,
                    "start_latitude": 45.0,
                    "start_longitude": -75.0,
                    "overview_polyline": "encoded_polyline_xyz",
                    "Route_Stop": [
                        {
                            "id": "96e19c69-104a-4f12-a720-f27ebea74ece",
                            "route_id": "7b8aa531-6083-42f2-a7a7-f475673e51c1",
                            "job_id": "ae9f4e41-2930-429c-b903-aa171474ff95",
                            "sequence_order": 1,
                            "status": "PENDING",
                            "Job": {
                                "id": "ae9f4e41-2930-429c-b903-aa171474ff95",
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
            "id": "01f1e484-e698-49c7-b5d1-b03aa3142c9b",
            "status": "COMPLETED",
            "Location": {
                "latitude": 45.01,
                "longitude": -75.01,
                "priority": 1,
                "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0",
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        # Existing job 2 (In Progress - acts as the starting coordinate for driver_1)
        {
            "id": "486bac20-2a06-4a96-a5a8-ffe0806ef70b",
            "status": "DISPATCHED",
            "Location": {
                "latitude": 45.02,
                "longitude": -75.02,
                "priority": 1,
                "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0",
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        # Existing job 3 (Pending stop on active route)
        {
            "id": "e2085de1-0027-491f-b760-d9b34ef2b4ca",
            "status": "DISPATCHED",
            "Location": {
                "latitude": 45.03,
                "longitude": -75.03,
                "priority": 1,
                "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0",
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        # New PENDING jobs to be planned by the solver
        {
            "id": "ae9f4e41-2930-429c-b903-aa171474ff95",
            "status": "PENDING",
            "Location": {
                "latitude": 45.20,
                "longitude": -75.20,
                "priority": 2,  # High priority
                "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0",
            },
            "Route_Stop": [{"Route": {"status": "ACTIVE"}}],
        },
        {
            "id": "8cbb7fe8-12d4-4287-9530-96914f2d8bed",
            "status": "PENDING",
            "Location": {
                "latitude": 45.30,
                "longitude": -75.30,
                "priority": 3,  # Emergency priority
                "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0",
            },
            "Route_Stop": [],
        },
        {
            "id": "e2085de1-1321-465k-m132-d9b34ef2b4ca",
            "status": "CANCELLED",
            "Location": {
                "latitude": 45.04,
                "longitude": -75.04,
                "priority": 1,
                "manager_id": "64e7a5c7-3ac0-4266-9fce-4cf3ae9cacc0",
            },
            "Route_Stop": [{"Route": {"status": "CANCELLED"}}],
        },
    ],
    
    # 4. Route_Stop raw table records
    "Route_Stop": [
        {"id": "04a521da-2136-466e-ae2e-28fabadd65cc", "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727", "job_id": "01f1e484-e698-49c7-b5d1-b03aa3142c9b", "sequence_order": 1, "status": "CLEARED"},
        {"id": "dfb245df-f10d-470c-bc8b-23b6ee13a6fc", "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727", "job_id": "486bac20-2a06-4a96-a5a8-ffe0806ef70b", "sequence_order": 2, "status": "IN_PROGRESS"},
        {"id": "c687f9bf-e887-4d82-b86d-f8cf5033459c", "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727", "job_id": "e2085de1-0027-491f-b760-d9b34ef2b4ca", "sequence_order": 3, "status": "PENDING"},
        {"id": "c687f9bf-r324-56y7-b354-g8cj4354353c", "route_id": "218d5f16-0f99-4b58-bb9c-a34d24f45727", "job_id": "e2085de1-0027-491f-b760-d9b34ef2b4ca", "sequence_order": 3, "status": "CANCELLED"},
        {"id": "96e19c69-104a-4f12-a720-f27ebea74ece", "route_id": "7b8aa531-6083-42f2-a7a7-f475673e51c1", "job_id": "ae9f4e41-2930-429c-b903-aa171474ff95", "sequence_order": 1, "status": "PENDING" }
    ],
}

mock_table_builders = {}

def create_mock_query_builder(table_name):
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

    def mock_insert(*args, **kwargs):
        print(f" BRANCH DETECTED: INSERT on table [{table_name}]")
        return builder

    def mock_update(*args, **kwargs):
        print(f" BRANCH DETECTED: UPDATE on table [{table_name}]")
        return builder

    def mock_delete(*args, **kwargs):
        print(f" BRANCH DETECTED: DELETE on table [{table_name}]")
        return builder

    def mock_select(*args, **kwargs):
        print(f" BRANCH DETECTED: SELECT on table [{table_name}]")
        return builder

    builder.insert.side_effect = mock_insert
    builder.update.side_effect = mock_update
    builder.select.side_effect = mock_select
    builder.delete.side_effect = mock_delete
    mock_table_builders[table_name] = builder

    # Finally, .execute().data returns your raw seed slice
    builder.execute.return_value.data = raw_db_seed.get(table_name, [])
    return builder