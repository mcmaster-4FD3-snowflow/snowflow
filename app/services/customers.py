from supabase import Client

from app.schemas.customer import Customer, CustomerCreate


def get_customers_by_manager_id(db: Client, manager_id: str) -> list[Customer]:
    customers_res = (
        db.table("Customer")
        .select("*")
        .eq("manager_id", manager_id)
        .order("company_name")
        .execute()
    )
    return [Customer.model_validate(row) for row in customers_res.data]


def create_customer(db: Client, payload: CustomerCreate, manager_id: str) -> Customer:
    customer_res = (
        db.table("Customer")
        .insert({**payload.model_dump(mode="json"), "manager_id": manager_id})
        .execute()
    )
    return Customer.model_validate(customer_res.data[0])
