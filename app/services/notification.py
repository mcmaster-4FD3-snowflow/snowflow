import os
import logging
import httpx
from supabase import Client
from app.config import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
# In local development use "onboarding@resend.dev"; in production use your verified domain
EMAIL_FROM = "onboarding@resend.dev"


async def notify_managers_of_pending_jobs(db: Client, triggered_locations: list[dict]):
    """
    1. Queries Supabase for all users with role='manager' to get their email addresses.
    2. Sends a transactional HTML notification email via Resend's REST API.
    """
    resend_api_key = settings.RESEND_API_KEY
    if not resend_api_key:
        print("RESEND_API_KEY not configured. Skipping manager email alert.")
        return

    # 1. Fetch manager emails from the Profile table
    try:
        manager_profiles = (
            db.table("Manager")
            .select("email")
            .execute()
        )
    except Exception as exc:
        print(f"Failed to query Profile table for managers: {exc}")
        return
    
    recipients = [
        p["email"] for p in (manager_profiles.data or []) if p.get("email")
    ]

    if not recipients:
        print(f"No manager email addresses found in Profile table.")
        return

    # 2. Build the email summary
    job_count = len(triggered_locations)
    site_items_html = "".join(
        f"<li><strong>{loc.get('name', 'Site')}</strong>: {loc.get('snow_depth_cm', 'N/A')} cm snowfall (Threshold: {loc.get('threshold_cm', 'N/A')} cm)</li>"
        for loc in triggered_locations
    )

    html_content = f"""
    <h2>SnowFlow Alert: New Clearing Jobs Created</h2>
    <p>The automated weather monitor has identified <strong>{job_count}</strong> location(s) that exceeded their snowfall accumulation threshold.</p>
    
    <h3>Triggered Locations:</h3>
    <ul>
        {site_items_html}
    </ul>

    <p>Please log in to the <strong>SnowFlow Dispatch Dashboard</strong> to verify driver availability and run route optimization.</p>
    """

    payload = {
        "from": EMAIL_FROM,
        "to": recipients,
        "subject": f"Snow Alert: {job_count} Site(s) Ready for Dispatch",
        "html": html_content,
    }

    headers = {
        "Authorization": f"Bearer {resend_api_key}",
        "Content-Type": "application/json",
    }

    # 3. Asynchronously post to Resend
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(RESEND_API_URL, headers=headers, json=payload)
            response.raise_for_status()
            print(f"Manager alert email dispatched to {recipients}. Response: {response.json()}")
    except Exception as exc:
        print(f"Failed to send manager notification email via Resend: {exc}", exc_info=True)