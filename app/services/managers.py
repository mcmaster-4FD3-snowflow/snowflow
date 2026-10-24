from supabase import Client

from app.schemas.manager import Manager


def get_manager_by_id(db: Client, manager_id: str) -> Manager | None:
    manager_res = db.table("Manager").select("*").eq("id", manager_id).execute()
    return Manager.model_validate(manager_res.data[0]) if manager_res.data else None
