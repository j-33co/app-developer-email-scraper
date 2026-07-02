import os
import json
import sqlite3
import threading
import webbrowser
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_cors import CORS
from dotenv import load_dotenv, set_key

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")
CORS(app)

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "outreach.db")

# ── Bootstrap ────────────────────────────────────────────────────────────────

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            provider TEXT NOT NULL,
            smtp_host TEXT,
            smtp_port INTEGER,
            app_password TEXT,
            is_default INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app_name TEXT,
            developer_name TEXT,
            email TEXT,
            website TEXT,
            platform TEXT,
            app_id TEXT,
            genre TEXT,
            rating REAL,
            reviews INTEGER,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            synced INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            account_id INTEGER,
            template_name TEXT,
            subject TEXT,
            body TEXT,
            status TEXT DEFAULT 'pending',
            sent_at TEXT,
            replied_at TEXT,
            booked_at TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            synced INTEGER DEFAULT 0,
            FOREIGN KEY (lead_id) REFERENCES leads(id),
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );
    """)
    conn.commit()
    conn.close()

# ── Helpers ──────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def has_email_account():
    conn = get_db()
    row = conn.execute("SELECT COUNT(*) as c FROM accounts").fetchone()
    conn.close()
    return row["c"] > 0

def get_setting(key, default=None):
    conn = get_db()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default

def save_setting(key, value):
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()

def get_stats():
    conn = get_db()
    leads = conn.execute("SELECT COUNT(*) as c FROM leads").fetchone()["c"]
    sent = conn.execute("SELECT COUNT(*) as c FROM campaigns WHERE status != 'pending'").fetchone()["c"]
    replied = conn.execute("SELECT COUNT(*) as c FROM campaigns WHERE status = 'replied'").fetchone()["c"]
    booked = conn.execute("SELECT COUNT(*) as c FROM campaigns WHERE status = 'booked'").fetchone()["c"]
    conn.close()
    return {"leads": leads, "sent": sent, "replied": replied, "booked": booked}

# ── Pages ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if not has_email_account():
        return redirect(url_for("onboarding"))
    stats = get_stats()
    supabase_url = os.getenv("SUPABASE_URL", "")
    supabase_configured = bool(supabase_url and supabase_url.strip())
    return render_template("index.html", stats=stats, supabase_configured=supabase_configured)

@app.route("/onboarding")
def onboarding():
    return render_template("onboarding.html")

@app.route("/search")
def search():
    if not has_email_account():
        return redirect(url_for("onboarding"))
    return render_template("search.html")

@app.route("/compose")
def compose():
    if not has_email_account():
        return redirect(url_for("onboarding"))
    conn = get_db()
    leads = conn.execute("SELECT * FROM leads ORDER BY created_at DESC").fetchall()
    accounts = conn.execute("SELECT * FROM accounts ORDER BY is_default DESC").fetchall()
    conn.close()
    calendly = get_setting("calendly_link", "")
    sender_name = get_setting("sender_name", os.getenv("SENDER_NAME", ""))
    return render_template("compose.html",
                           leads=[dict(l) for l in leads],
                           accounts=[dict(a) for a in accounts],
                           calendly=calendly,
                           sender_name=sender_name)

@app.route("/tracker")
def tracker():
    if not has_email_account():
        return redirect(url_for("onboarding"))
    conn = get_db()
    rows = conn.execute("""
        SELECT c.*, l.app_name, l.developer_name, l.email as dev_email,
               a.email as sender_email
        FROM campaigns c
        LEFT JOIN leads l ON c.lead_id = l.id
        LEFT JOIN accounts a ON c.account_id = a.id
        ORDER BY c.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("tracker.html", campaigns=[dict(r) for r in rows])

@app.route("/settings")
def settings():
    conn = get_db()
    accounts = conn.execute("SELECT * FROM accounts ORDER BY is_default DESC").fetchall()
    conn.close()
    return render_template("settings.html",
                           accounts=[dict(a) for a in accounts],
                           calendly=get_setting("calendly_link", ""),
                           sender_name=get_setting("sender_name", ""),
                           supabase_url=os.getenv("SUPABASE_URL", ""),
                           supabase_key=os.getenv("SUPABASE_ANON_KEY", ""))

# ── API — Accounts ────────────────────────────────────────────────────────────

@app.route("/api/setup/gmail", methods=["POST"])
def setup_gmail():
    data = request.json
    email = data.get("email", "").strip()
    password = data.get("app_password", "").strip()
    label = data.get("label", "My Gmail").strip()
    if not email or not password:
        return jsonify({"ok": False, "error": "Email and App Password are required."})

    # Test connection
    try:
        import yagmail
        yag = yagmail.SMTP(email, password)
        yag.close()
    except Exception as e:
        return jsonify({"ok": False, "error": f"Could not connect: {str(e)}"})

    conn = get_db()
    # First account becomes default
    is_first = conn.execute("SELECT COUNT(*) as c FROM accounts").fetchone()["c"] == 0
    conn.execute("""
        INSERT OR REPLACE INTO accounts (label, email, provider, smtp_host, smtp_port, app_password, is_default)
        VALUES (?, ?, 'gmail', 'smtp.gmail.com', 587, ?, ?)
    """, (label, email, password, 1 if is_first else 0))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/setup/smtp", methods=["POST"])
def setup_smtp():
    data = request.json
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()
    host = data.get("smtp_host", "").strip()
    port = int(data.get("smtp_port", 465))
    label = data.get("label", email).strip()

    # Test connection
    try:
        import smtplib, ssl
        context = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=context) as s:
                s.login(email, password)
        else:
            with smtplib.SMTP(host, port) as s:
                s.starttls(context=context)
                s.login(email, password)
    except Exception as e:
        return jsonify({"ok": False, "error": f"Could not connect: {str(e)}"})

    provider = "mailru" if "mail.ru" in host else "smtp"
    conn = get_db()
    is_first = conn.execute("SELECT COUNT(*) as c FROM accounts").fetchone()["c"] == 0
    conn.execute("""
        INSERT OR REPLACE INTO accounts (label, email, provider, smtp_host, smtp_port, app_password, is_default)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (label, email, provider, host, port, password, 1 if is_first else 0))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/accounts/<int:account_id>", methods=["DELETE"])
def delete_account(account_id):
    conn = get_db()
    conn.execute("DELETE FROM accounts WHERE id=?", (account_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/accounts/<int:account_id>/default", methods=["POST"])
def set_default_account(account_id):
    conn = get_db()
    conn.execute("UPDATE accounts SET is_default=0")
    conn.execute("UPDATE accounts SET is_default=1 WHERE id=?", (account_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

# ── API — Settings ────────────────────────────────────────────────────────────

@app.route("/api/settings", methods=["POST"])
def update_settings():
    data = request.json
    for key in ["calendly_link", "sender_name"]:
        if key in data:
            save_setting(key, data[key])
    return jsonify({"ok": True})

@app.route("/api/settings/supabase", methods=["POST"])
def save_supabase():
    data = request.json
    url = data.get("url", "").strip()
    key = data.get("key", "").strip()
    if not url or not key:
        return jsonify({"ok": False, "error": "Both URL and Key are required."})

    env_path = os.path.join(os.path.dirname(__file__), ".env")
    set_key(env_path, "SUPABASE_URL", url)
    set_key(env_path, "SUPABASE_ANON_KEY", key)
    os.environ["SUPABASE_URL"] = url
    os.environ["SUPABASE_ANON_KEY"] = key
    return jsonify({"ok": True})

# ── API — Scraper ─────────────────────────────────────────────────────────────

@app.route("/api/scrape", methods=["POST"])
def scrape():
    data = request.json
    keyword = data.get("keyword", "").strip()
    platform = data.get("platform", "both")
    limit = min(int(data.get("limit", 20)), 50)

    if not keyword:
        return jsonify({"ok": False, "error": "Keyword is required."})

    results = []
    if platform in ("play", "both"):
        from scraper.play_store import scrape_play_store
        results += scrape_play_store(keyword, limit)
    if platform in ("appstore", "both"):
        from scraper.app_store import scrape_app_store
        results += scrape_app_store(keyword, limit)

    return jsonify({"ok": True, "results": results})

@app.route("/api/leads", methods=["GET"])
def get_leads():
    conn = get_db()
    rows = conn.execute("SELECT * FROM leads ORDER BY created_at DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/leads", methods=["POST"])
def add_leads():
    items = request.json  # list of lead dicts
    conn = get_db()
    added = 0
    for item in items:
        try:
            conn.execute("""
                INSERT OR IGNORE INTO leads
                    (app_name, developer_name, email, website, platform, app_id, genre, rating, reviews)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item.get("app_name"), item.get("developer_name"),
                item.get("email"), item.get("website"),
                item.get("platform"), item.get("app_id"),
                item.get("genre"), item.get("rating"), item.get("reviews")
            ))
            added += 1
        except Exception:
            pass
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "added": added})

@app.route("/api/leads/<int:lead_id>", methods=["DELETE"])
def delete_lead(lead_id):
    conn = get_db()
    conn.execute("DELETE FROM leads WHERE id=?", (lead_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

# ── API — Send Email ──────────────────────────────────────────────────────────

@app.route("/api/send", methods=["POST"])
def send_email():
    data = request.json
    lead_ids = data.get("lead_ids", [])
    account_id = data.get("account_id")
    template_name = data.get("template_name", "")
    subject_tpl = data.get("subject", "")
    body_tpl = data.get("body", "")

    conn = get_db()
    account = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
    if not account:
        account = conn.execute("SELECT * FROM accounts WHERE is_default=1").fetchone()
    if not account:
        return jsonify({"ok": False, "error": "No email account found."})

    account = dict(account)
    results = []

    for lead_id in lead_ids:
        lead = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        if not lead:
            continue
        lead = dict(lead)
        if not lead.get("email"):
            results.append({"lead_id": lead_id, "ok": False, "error": "No email address"})
            continue

        calendly = get_setting("calendly_link", "")
        sender_name = get_setting("sender_name", account["email"].split("@")[0])

        subject = subject_tpl.replace("{{app_name}}", lead.get("app_name") or "") \
                             .replace("{{developer_name}}", lead.get("developer_name") or "there") \
                             .replace("{{sender_name}}", sender_name)

        body = body_tpl.replace("{{app_name}}", lead.get("app_name") or "") \
                       .replace("{{developer_name}}", lead.get("developer_name") or "there") \
                       .replace("{{calendly_link}}", calendly) \
                       .replace("{{sender_name}}", sender_name)

        from mailer.sender import send
        ok, err = send(account, lead["email"], subject, body)

        now = datetime.utcnow().isoformat()
        conn.execute("""
            INSERT INTO campaigns (lead_id, account_id, template_name, subject, body, status, sent_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (lead_id, account["id"], template_name, subject, body,
              "sent" if ok else "failed", now if ok else None))
        conn.commit()
        results.append({"lead_id": lead_id, "ok": ok, "error": err})

    conn.close()
    return jsonify({"ok": True, "results": results})

# ── API — Campaign Updates ────────────────────────────────────────────────────

@app.route("/api/campaigns/<int:campaign_id>/status", methods=["POST"])
def update_campaign_status(campaign_id):
    data = request.json
    status = data.get("status")
    now = datetime.utcnow().isoformat()
    conn = get_db()
    if status == "replied":
        conn.execute("UPDATE campaigns SET status=?, replied_at=? WHERE id=?", (status, now, campaign_id))
    elif status == "booked":
        conn.execute("UPDATE campaigns SET status=?, booked_at=? WHERE id=?", (status, now, campaign_id))
    else:
        conn.execute("UPDATE campaigns SET status=? WHERE id=?", (status, campaign_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

# ── API — Supabase Sync ───────────────────────────────────────────────────────

@app.route("/api/sync", methods=["POST"])
def sync_to_supabase():
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_ANON_KEY", "").strip()

    # First-time setup: credentials provided in request body
    body = request.json or {}
    if body.get("url") and body.get("key"):
        url = body["url"].strip()
        key = body["key"].strip()
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        set_key(env_path, "SUPABASE_URL", url)
        set_key(env_path, "SUPABASE_ANON_KEY", key)
        os.environ["SUPABASE_URL"] = url
        os.environ["SUPABASE_ANON_KEY"] = key

    if not url or not key:
        return jsonify({"ok": False, "needs_setup": True})

    from db.supabase_sync import push_to_supabase
    ok, msg = push_to_supabase(url, key)
    return jsonify({"ok": ok, "message": msg})

@app.route("/api/sync/status", methods=["GET"])
def sync_status():
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_ANON_KEY", "").strip()
    configured = bool(url and key)
    return jsonify({"configured": configured})

# ── API — Export ──────────────────────────────────────────────────────────────

@app.route("/api/export/csv")
def export_csv():
    import csv, io
    conn = get_db()
    rows = conn.execute("""
        SELECT l.app_name, l.developer_name, l.email, l.platform,
               c.template_name, c.status, c.sent_at, c.replied_at, c.booked_at
        FROM campaigns c
        LEFT JOIN leads l ON c.lead_id = l.id
        ORDER BY c.created_at DESC
    """).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["App", "Developer", "Email", "Platform", "Template", "Status", "Sent", "Replied", "Booked"])
    for r in rows:
        writer.writerow(list(r))

    from flask import Response
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=outreach_export.csv"}
    )

# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5050, debug=False)
