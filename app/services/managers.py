from supabase import Client

def get_manager_by_id(db: Client, manager_id: str) -> dict | None:
    manager_res = db.table("Manager").select("*").eq("id", manager_id).execute()
    return manager_res.data[0] if manager_res.data else None
