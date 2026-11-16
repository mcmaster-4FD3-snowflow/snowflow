from unittest.mock import MagicMock
from uuid import uuid4
from app.schemas.customer import CustomerCreate, Customer
from app.services.customers import create_customer, get_customers_by_manager_id
import pytest
from uuid import uuid4
from datetime import datetime, timezone

from tests.mock_data import mock_table_builders, create_mock_query_builder
from tests.mock_data import (
    MANAGER_ID, CUSTOMER_1
)

def test_create_customer():
  mock_table_builders.clear()
  mock_db = MagicMock()
  mock_db_row = {
        "id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "company_name": "Company 2",
        "contact_name": "Jane Doe", 
        "email" : "jane@tester.com", 
        "phone": "111-111-1111", 
        "manager_id": MANAGER_ID
    }

  mock_db.table.return_value.insert.return_value.execute.return_value.data = [mock_db_row]

  payload = CustomerCreate(company_name="Company 2",
                           contact_name= "Jane Doe",
                           email= "jane@tester.com",
                           phone= "111-111-1111")
  
  response = create_customer(mock_db, payload, manager_id=MANAGER_ID)

  assert isinstance(response, Customer)
  assert response.company_name == "Company 2"
  assert response.id is not None
  assert str(response.id) == mock_db_row.get("id")
  assert response.contact_name ==  "Jane Doe"
  assert response.email == "jane@tester.com"
  assert response.phone == "111-111-1111"
  assert str(response.manager_id) ==  MANAGER_ID
  assert response.created_at  is not None
  assert response.created_at.isoformat()  == mock_db_row.get("created_at")

def test_get_customer_by_manager_id():
  mock_table_builders.clear()
    # 1. Create the mock database client (passed directly as 'db')
  mock_db = MagicMock()
  mock_db.table.side_effect = create_mock_query_builder

  response = get_customers_by_manager_id(mock_db, manager_id=MANAGER_ID)

  assert isinstance(response[0], Customer)
  assert response[0].company_name == "test company"
  assert response[0].id is not None
  assert str(response[0].id) == CUSTOMER_1
  assert response[0].contact_name ==  "John Smith"
  assert response[0].email == "test@tester.com"
  assert response[0].phone == "888-888-8888"
  assert str(response[0].manager_id) ==  MANAGER_ID
  assert response[0].created_at  is not None
