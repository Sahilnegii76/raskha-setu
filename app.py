from flask import Flask, request, jsonify, session, send_from_directory, redirect
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3, subprocess, datetime, os

app = Flask(__name__, static_folder="static")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")
DB = "raksha.db"
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=False)

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def now():
    return datetime.datetime.now().strftime("%d-%m-%Y %H:%M")

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT, phone TEXT UNIQUE, password TEXT,
          role TEXT DEFAULT 'user', created TEXT);
        CREATE TABLE IF NOT EXISTS requests(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER, name TEXT, phone TEXT, type TEXT,
          location TEXT, people INTEGER, priority TEXT, status TEXT,
          lat REAL, lng REAL, description TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS alerts(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          message TEXT, level TEXT, sent_sms INTEGER DEFAULT 0,
          created_by TEXT, created TEXT);
        """)
        if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            c.execute("INSERT INTO users(name,phone,password,role,created) VALUES(?,?,?,?,?)",
                      ("Admin", "admin", generate_password_hash("admin123"), "admin", now()))

init()

def need(role=None):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if "uid" not in session:
                return jsonify(error="Login karo"), 401
            if role and session.get("role") != role:
                return jsonify(error="Permission nahi hai"), 403
            return f(*a, **k)
        return w
    return deco

def send_sms(number, text):
    if not number or not any(ch.isdigit() for ch in number):
        return False
    try:
        r = subprocess.run(["termux-sms-send", "-n", number, text],
                           capture_output=True, text=True, timeout=20)
        return r.returncode == 0
    except Exception:
        return False

# ---------- Pages ----------
@app.get("/")
def home():
    if "uid" not in session:
        return redirect("/login")
    return redirect("/admin" if session["role"] == "admin" else "/user")

@app.get("/login")
def login_page():
    return send_from_directory("pages", "login.html")

@app.get("/user")
def user_page():
    if session.get("role") != "user":
        return redirect("/login")
    return send_from_directory("pages", "user.html")

@app.get("/admin")
def admin_page():
    if session.get("role") != "admin":
        return redirect("/login")
    return send_from_directory("pages", "admin.html")

# ---------- Auth ----------
@app.post("/api/register")
def register():
    j = request.get_json(silent=True) or {}
    name, phone, pw = j.get("name", "").strip(), j.get("phone", "").strip(), j.get("password", "")
    if not name or not phone or len(pw) < 4:
        return jsonify(error="Naam, phone aur 4+ letter ka password do"), 400
    try:
        with db() as c:
            cur = c.execute("INSERT INTO users(name,phone,password,role,created) VALUES(?,?,?,?,?)",
                            (name, phone, generate_password_hash(pw), "user", now()))
            uid = cur.lastrowid
    except sqlite3.IntegrityError:
        return jsonify(error="Ye phone pehle se registered hai"), 400
    session.update(uid=uid, role="user", name=name)
    return jsonify(ok=True, role="user")

@app.post("/api/login")
def login():
    j = request.get_json(silent=True) or {}
    u = db().execute("SELECT * FROM users WHERE phone=?", (j.get("phone", "").strip(),)).fetchone()
    if not u or not check_password_hash(u["password"], j.get("password", "")):
        return jsonify(error="Phone ya password galat hai"), 401
    session.update(uid=u["id"], role=u["role"], name=u["name"])
    return jsonify(ok=True, role=u["role"])

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)

@app.get("/api/me")
@need()
def me():
    return jsonify(name=session["name"], role=session["role"])

# ---------- User ----------
@app.post("/api/requests")
@need("user")
def add_request():
    j = request.get_json(silent=True) or {}
    try:
        people = int(j.get("people", 1))
    except ValueError:
        people = 1
    typ = j.get("type", "Other")
    high = typ in ("Medical Emergency", "Building Collapse") or people >= 10
    u = db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    with db() as c:
        c.execute("""INSERT INTO requests(user_id,name,phone,type,location,people,priority,status,lat,lng,description,created)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (u["id"], u["name"], u["phone"], typ, j.get("location", ""), people,
                   "High" if high else "Medium", "Pending",
                   j.get("lat"), j.get("lng"), j.get("description", ""), now()))
    return jsonify(ok=True)

@app.get("/api/my-requests")
@need("user")
def my_requests():
    rows = db().execute("SELECT * FROM requests WHERE user_id=? ORDER BY id DESC",
                        (session["uid"],)).fetchall()
    return jsonify([dict(r) for r in rows])

@app.get("/api/alerts")
@need()
def alerts():
    rows = db().execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 20").fetchall()
    return jsonify([dict(r) for r in rows])

# ---------- Admin ----------
@app.get("/api/admin/requests")
@need("admin")
def admin_requests():
    rows = db().execute("""SELECT * FROM requests ORDER BY
        CASE priority WHEN 'High' THEN 0 ELSE 1 END, id DESC""").fetchall()
    return jsonify([dict(r) for r in rows])

@app.patch("/api/admin/requests/<int:i>")
@need("admin")
def admin_status(i):
    with db() as c:
        c.execute("UPDATE requests SET status=? WHERE id=?",
                  ((request.get_json(silent=True) or {}).get("status", "Pending"), i))
    return jsonify(ok=True)

@app.delete("/api/admin/requests/<int:i>")
@need("admin")
def admin_delete(i):
    with db() as c:
        c.execute("DELETE FROM requests WHERE id=?", (i,))
    return jsonify(ok=True)

@app.get("/api/admin/users")
@need("admin")
def admin_users():
    rows = db().execute("""SELECT u.id,u.name,u.phone,u.created,
        (SELECT COUNT(*) FROM requests r WHERE r.user_id=u.id) AS total
        FROM users u WHERE u.role='user' ORDER BY u.id DESC""").fetchall()
    return jsonify([dict(r) for r in rows])

@app.post("/api/admin/alert")
@need("admin")
def admin_alert():
    j = request.get_json(silent=True) or {}
    msg = j.get("message", "").strip()
    if not msg:
        return jsonify(error="Message likho"), 400
    level = j.get("level", "Info")
    sent = 0
    if j.get("sms"):
        for u in db().execute("SELECT phone FROM users WHERE role='user'").fetchall():
            if send_sms(u["phone"], f"[RAKSHA SETU {level.upper()}] {msg}"):
                sent += 1
    with db() as c:
        c.execute("INSERT INTO alerts(message,level,sent_sms,created_by,created) VALUES(?,?,?,?,?)",
                  (msg, level, sent, session["name"], now()))
    return jsonify(ok=True, sent=sent)

@app.post("/api/admin/sms-request/<int:i>")
@need("admin")
def sms_reporter(i):
    r = db().execute("SELECT phone FROM requests WHERE id=?", (i,)).fetchone()
    msg = (request.get_json(silent=True) or {}).get("message", "").strip()
    if not r or not msg:
        return jsonify(error="Request ya message nahi mila"), 400
    ok = send_sms(r["phone"], f"[RAKSHA SETU] {msg}")
    return jsonify(ok=ok, error="" if ok else "SMS fail (Termux:API permission/SIM check karo)")

# ---------- Extra modules ----------
import flood
flood.register(app, db, need, send_sms, now)
import sensor
sensor.register(app, db, need, send_sms, now)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)