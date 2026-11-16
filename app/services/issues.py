from supabase import Client

from app.schemas.issue import Issue, ReportIssueResponse, ReportIssueRequest

def report_issue_for_job(db: Client, user_id: str, payload: ReportIssueRequest):
    db.table("Issue").insert({
                "creator_id": str(user_id.sub),
                "job_id": str(payload.job_id),
                "reason": payload.reason,
                "additional_details": payload.additional_details,
    }).execute()
 
def get_issues_by_manager_id(db: Client, manager_id: str):
    issues_res = db.table("Issue").select("*, Driver!inner(id)").eq("Driver.manager_id", manager_id).execute()

    return [Issue.model_validate(row) for row in issues_res.data]



