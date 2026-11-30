from flask import request, jsonify, session, send_from_directory, redirect
import secrets, time

UNITS = {"water_level": "m", "rain": "mm/h", "temperature": "°C", "humidity": "%"}
LABEL = {"water_level": "Water Level", "rain": "Rain", "temperature": "Temperature", "humidity": "Humidity"}

def register(app, db, need, send_sms, now):
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS sensors(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, type TEXT,
          station_id INTEGER, api_key TEXT UNIQUE, warn REAL, danger REAL,
          sms INTEGER DEFAULT 0, value REAL, status TEXT DEFAULT 'Normal',
          ts INTEGER DEFAULT 0, updated TEXT);
        CREATE TABLE IF NOT EXISTS sensor_data(
          id INTEGER PRIMARY KEY AUTOINCREMENT, sensor_id INTEGER,
          value REAL, ts INTEGER);
        """)

    def status_of(v, warn, danger):
        if danger is not None and v >= danger:
            return "Danger"
        if warn is not None and v >= warn:
            return "Warning"
        return "Normal"

    def push_alert(msg, level, sms):
        sent = 0
        if sms:
            for u in db().execute("SELECT phone FROM users WHERE role='user'").fetchall():
                if send_sms(u["phone"], f"[RAKSHA SETU {level.upper()}] {msg}"):
                    sent += 1
        with db() as c:
            c.execute("INSERT INTO alerts(message,level,sent_sms,created_by,created) VALUES(?,?,?,?,?)",
                      (msg, level, sent, "Sensor", now()))

    @app.get("/sensors")
    def sensors_page():
        if "uid" not in session:
            return redirect("/login")
        return send_from_directory("pages", "sensors.html")

    @app.post("/api/sensor/data")
    def sensor_data():
        j = request.get_json(silent=True) or {}
        s = db().execute("SELECT * FROM sensors WHERE api_key=?", (str(j.get("key", "")),)).fetchone()
        if not s:
            return jsonify(error="Invalid key"), 401
        try:
            v = float(j["value"])
        except (KeyError, ValueError, TypeError):
            return jsonify(error="value number me bhejo"), 400

        new = status_of(v, s["warn"], s["danger"])
        prev = s["status"]
        ts = int(time.time())

        with db() as c:
            if s["type"] == "water_level" and s["station_id"]:
                st = c.execute("SELECT * FROM stations WHERE id=?", (s["station_id"],)).fetchone()
                if st:
                    new = status_of(v, st["warning"], st["danger"])
                    prev = st["status"]
                    c.execute("UPDATE stations SET level=?, status=?, updated=? WHERE id=?",
                              (v, new, now(), st["id"]))
                    c.execute("INSERT INTO readings(station_id,level,created) VALUES(?,?,?)",
                              (st["id"], v, now()))
            c.execute("UPDATE sensors SET value=?, status=?, ts=?, updated=? WHERE id=?",
                      (v, new, ts, now(), s["id"]))
            c.execute("INSERT INTO sensor_data(sensor_id,value,ts) VALUES(?,?,?)", (s["id"], v, ts))
            c.execute("""DELETE FROM sensor_data WHERE sensor_id=? AND id NOT IN
                (SELECT id FROM sensor_data WHERE sensor_id=? ORDER BY id DESC LIMIT 200)""",
                      (s["id"], s["id"]))

        alerted = False
        if new != prev and new in ("Warning", "Danger"):
            alerted = True
            unit = UNITS.get(s["type"], "")
            push_alert(f"SENSOR {new.upper()}: {s['name']} ({LABEL.get(s['type'])}) ki reading {v} {unit} "
                       f"aayi hai. Savdhaan rahein aur surakshit jagah jaayein.",
                       "Critical" if new == "Danger" else "Warning", bool(s["sms"]))
        return jsonify(ok=True, status=new, alert=alerted)

    @app.get("/api/sensors")
    @need()
    def sensors_list():
        out = []
        for s in db().execute("SELECT * FROM sensors ORDER BY id DESC").fetchall():
            d = dict(s)
            d["unit"] = UNITS.get(s["type"], "")
            d["online"] = bool(s["ts"]) and (time.time() - s["ts"] < 300)
            h = db().execute("SELECT value FROM sensor_data WHERE sensor_id=? ORDER BY id DESC LIMIT 20",
                             (s["id"],)).fetchall()
            d["history"] = [r["value"] for r in reversed(h)]
            if session.get("role") != "admin":
                d.pop("api_key", None)
            out.append(d)
        return jsonify(out)

    @app.post("/api/admin/sensors")
    @need("admin")
    def sensor_add():
        j = request.get_json(silent=True) or {}
        name = (j.get("name") or "").strip()
        typ = j.get("type")
        if not name or typ not in UNITS:
            return jsonify(error="Naam aur sahi type do"), 400

        def num(x):
            try:
                return float(x) if x not in (None, "") else None
            except ValueError:
                return None

        try:
            sid = int(j["station_id"]) if j.get("station_id") else None
        except ValueError:
            sid = None
        key = secrets.token_hex(8)
        with db() as c:
            c.execute("""INSERT INTO sensors(name,type,station_id,api_key,warn,danger,sms,updated)
                VALUES(?,?,?,?,?,?,?,?)""",
                      (name, typ, sid, key, num(j.get("warn")), num(j.get("danger")),
                       1 if j.get("sms") else 0, "-"))
        return jsonify(ok=True, key=key)

    @app.delete("/api/admin/sensors/<int:i>")
    @need("admin")
    def sensor_del(i):
        with db() as c:
            c.execute("DELETE FROM sensor_data WHERE sensor_id=?", (i,))
            c.execute("DELETE FROM sensors WHERE id=?", (i,))
        return jsonify(ok=True)