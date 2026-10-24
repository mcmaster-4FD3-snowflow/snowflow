from supabase import Client

from app.schemas.customer import Customer


def get_customers_by_manager_id(db: Client, manager_id: str) -> list[Customer]:
    customers_res = (
        db.table("Customer")
        .select("*")
        .eq("manager_id", manager_id)
        .order("company_name")
        .execute()
    )
    return [Customer.model_validate(row) for row in customers_res.data]
