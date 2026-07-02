import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "outreach.db")


def _get_local():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def push_to_supabase(url: str, key: str) -> tuple[bool, str]:
    """Push all local leads and campaigns to Supabase."""
    try:
        from supabase import create_client
        sb = create_client(url, key)

        conn = _get_local()

        # ── Ensure tables exist in Supabase ──────────────────────────────────
        # Tables must be created manually in Supabase dashboard or via migration.
        # We silently attempt upserts and surface errors clearly.

        # ── Push leads ────────────────────────────────────────────────────────
        leads = conn.execute(
            "SELECT * FROM leads WHERE synced=0 OR synced IS NULL"
        ).fetchall()

        leads_data = [
            {
                "app_name": r["app_name"],
                "developer_name": r["developer_name"],
                "email": r["email"],
                "website": r["website"],
                "platform": r["platform"],
                "app_id": r["app_id"],
                "genre": r["genre"],
                "rating": r["rating"],
                "reviews": r["reviews"],
                "notes": r["notes"],
                "created_at": r["created_at"],
            }
            for r in leads
        ]

        if leads_data:
            sb.table("leads").upsert(leads_data, on_conflict="app_id,platform").execute()
            conn.execute("UPDATE leads SET synced=1 WHERE synced=0 OR synced IS NULL")

        # ── Push campaigns ────────────────────────────────────────────────────
        campaigns = conn.execute(
            "SELECT c.*, l.app_id, l.platform FROM campaigns c "
            "LEFT JOIN leads l ON c.lead_id = l.id "
            "WHERE c.synced=0 OR c.synced IS NULL"
        ).fetchall()

        campaigns_data = [
            {
                "template_name": r["template_name"],
                "subject": r["subject"],
                "status": r["status"],
                "sent_at": r["sent_at"],
                "replied_at": r["replied_at"],
                "booked_at": r["booked_at"],
                "notes": r["notes"],
                "created_at": r["created_at"],
                "lead_app_id": r["app_id"],
                "lead_platform": r["platform"],
            }
            for r in campaigns
        ]

        if campaigns_data:
            sb.table("campaigns").insert(campaigns_data).execute()
            conn.execute("UPDATE campaigns SET synced=1 WHERE synced=0 OR synced IS NULL")

        conn.commit()
        conn.close()

        total = len(leads_data) + len(campaigns_data)
        if total == 0:
            return True, "Everything is already up to date ✅"
        return True, f"Synced {len(leads_data)} leads and {len(campaigns_data)} campaigns ✅"

    except Exception as e:
        return False, f"Sync failed: {str(e)}"
