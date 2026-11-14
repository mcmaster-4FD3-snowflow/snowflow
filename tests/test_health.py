"""Health endpoint tests: / and /db-test."""

from tests.conftest import customer_row, fake_table, location_row, route_row


def test_root_returns_hello(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.json() == {"message": "Hello World from SnowFlow API!"}


def test_db_test_reports_counts(client, db):
    tables = {
        "Customer": fake_table([customer_row(), customer_row()]),
        "Location": fake_table([location_row()]),
        "Route": fake_table([route_row()]),
    }
    db.table.side_effect = lambda name: tables[name]

    res = client.get("/db-test")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "connected"
    assert body["counts"] == {"customers": 2, "locations": 1, "active_routes": 1}
    assert len(body["sample_customers"]) == 2
    tables["Route"].eq.assert_called_once_with("status", "ACTIVE")


def test_db_test_empty_database(client, db):
    db.table.side_effect = lambda name: fake_table([])
    res = client.get("/db-test")
    assert res.status_code == 200
    assert res.json()["counts"] == {"customers": 0, "locations": 0, "active_routes": 0}


def test_db_test_connection_failure(client, db):
    db.table.side_effect = lambda name: fake_table(error=ConnectionError("unreachable"))
    res = client.get("/db-test")
    assert res.status_code == 500
    assert "Database connection failed" in res.json()["detail"]
    assert "unreachable" in res.json()["detail"]


def test_db_test_does_not_need_auth(client, db):
    db.table.side_effect = lambda name: fake_table([])
    assert client.get("/db-test").status_code == 200
