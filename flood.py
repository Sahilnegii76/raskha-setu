from flask import request, jsonify, session, send_from_directory, redirect

def register(app, db, need, send_sms, now):
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS stations(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, river TEXT,
          lat REAL, lng REAL, warning REAL, danger REAL,
          level REAL, status TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS readings(
          id INTEGER PRIMARY KEY AUTOINCREMENT, station_id INTEGER,
          level REAL, created TEXT);
        CREATE TABLE IF NOT EXISTS disasters(
          id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, title TEXT,
          location TEXT, severity TEXT, status TEXT, description TEXT,
          lat REAL, lng REAL, created TEXT);
        CREATE TABLE IF NOT EXISTS shelters(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, location TEXT,
          capacity INTEGER, occupied INTEGER DEFAULT 0, phone TEXT,
          lat REAL, lng REAL);
        """)

    def status_of(level, warning, danger):
        if level >= danger:
            return "Danger"
        if level >= warning:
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
                      (msg, level, sent, session.get("name", "System"), now()))
        return sent

    @app.get("/admin/disaster")
    def admin_disaster_page():
        if session.get("role") != "admin":
            return redirect("/login")
        return send_from_directory("pages", "admin-disaster.html")

    @app.get("/user/disaster")
    def user_disaster_page():
        if session.get("role") != "user":
            return redirect("/login")
        return send_from_directory("pages", "user-disaster.html")

    # ---------- Stations ----------
    @app.get("/api/stations")
    @need()
    def stations_list():
        out = []
        for s in db().execute("SELECT * FROM stations ORDER BY id DESC").fetchall():
            d = dict(s)
            h = [r["level"] for r in db().execute(
                "SELECT level FROM readings WHERE station_id=? ORDER BY id DESC LIMIT 2",
                (s["id"],)).fetchall()]
            d["trend"] = "steady"
            if len(h) == 2:
                d["trend"] = "up" if h[0] > h[1] else "down" if h[0] < h[1] else "steady"
            out.append(d)
        return jsonify(out)

    @app.post("/api/admin/stations")
    @need("admin")
    def station_add():
        j = request.get_json(silent=True) or {}
        try:
            warning = float(j["warning"]); danger = float(j["danger"])
            level = float(j.get("level") or 0)
        except (KeyError, ValueError, TypeError):
            return jsonify(error="Warning aur Danger level number me do"), 400
        name = (j.get("name") or "").strip()
        if not name or j.get("lat") is None:
            return jsonify(error="Naam do aur map pe location chuno"), 400
        st = status_of(level, warning, danger)
        with db() as c:
            cur = c.execute("""INSERT INTO stations(name,river,lat,lng,warning,danger,level,status,updated)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (name, j.get("river", ""), j["lat"], j["lng"], warning, danger, level, st, now()))
            c.execute("INSERT INTO readings(station_id,level,created) VALUES(?,?,?)",
                      (cur.lastrowid, level, now()))
        return jsonify(ok=True)

    @app.post("/api/admin/stations/<int:i>/level")
    @need("admin")
    def station_level(i):
        j = request.get_json(silent=True) or {}
        try:
            level = float(j["level"])
        except (KeyError, ValueError, TypeError):
            return jsonify(error="Level number me do"), 400
        s = db().execute("SELECT * FROM stations WHERE id=?", (i,)).fetchone()
        if not s:
            return jsonify(error="Station nahi mila"), 404
        new = status_of(level, s["warning"], s["danger"])
        with db() as c:
            c.execute("UPDATE stations SET level=?, status=?, updated=? WHERE id=?",
                      (level, new, now(), i))
            c.execute("INSERT INTO readings(station_id,level,created) VALUES(?,?,?)",
                      (i, level, now()))
        sent, auto = 0, False
        if new != s["status"] and new in ("Warning", "Danger"):
            auto = True
            lv = "Critical" if new == "Danger" else "Warning"
            sent = push_alert(
                f"FLOOD {new.upper()}: {s['name']} ({s['river']}) par paani {level} m. "
                f"Danger line {s['danger']} m. Nadi ke paas ke log surakshit jagah jaayein.",
                lv, bool(j.get("sms")))
        return jsonify(ok=True, status=new, auto_alert=auto, sent=sent)

    @app.delete("/api/admin/stations/<int:i>")
    @need("admin")
    def station_del(i):
        with db() as c:
            c.execute("DELETE FROM readings WHERE station_id=?", (i,))
            c.execute("DELETE FROM stations WHERE id=?", (i,))
        return jsonify(ok=True)

    # ---------- Disasters ----------
    @app.get("/api/disasters")
    @need()
    def disasters_list():
        rows = db().execute("""SELECT * FROM disasters ORDER BY
            CASE status WHEN 'Active' THEN 0 ELSE 1 END, id DESC""").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/admin/disasters")
    @need("admin")
    def disaster_add():
        j = request.get_json(silent=True) or {}
        title = (j.get("title") or "").strip()
        if not title:
            return jsonify(error="Title likho"), 400
        sev = j.get("severity", "Medium")
        with db() as c:
            c.execute("""INSERT INTO disasters(type,title,location,severity,status,description,lat,lng,created)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (j.get("type", "Other"), title, j.get("location", ""), sev, "Active",
                 j.get("description", ""), j.get("lat"), j.get("lng"), now()))
        sent = 0
        if j.get("alert"):
            lv = "Critical" if sev in ("High", "Critical") else "Warning"
            sent = push_alert(f"{j.get('type', 'Disaster')}: {title} ({j.get('location', '')}). "
                              f"{j.get('description', '')}", lv, bool(j.get("sms")))
        return jsonify(ok=True, sent=sent)

    @app.patch("/api/admin/disasters/<int:i>")
    @need("admin")
    def disaster_status(i):
        st = (request.get_json(silent=True) or {}).get("status", "Active")
        with db() as c:
            c.execute("UPDATE disasters SET status=? WHERE id=?", (st, i))
        return jsonify(ok=True)

    @app.delete("/api/admin/disasters/<int:i>")
    @need("admin")
    def disaster_del(i):
        with db() as c:
            c.execute("DELETE FROM disasters WHERE id=?", (i,))
        return jsonify(ok=True)

    # ---------- Shelters ----------
    @app.get("/api/shelters")
    @need()
    def shelters_list():
        rows = db().execute("SELECT * FROM shelters ORDER BY id DESC").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/admin/shelters")
    @need("admin")
    def shelter_add():
        j = request.get_json(silent=True) or {}
        name = (j.get("name") or "").strip()
        if not name:
            return jsonify(error="Shelter ka naam likho"), 400
        try:
            cap = int(j.get("capacity") or 0)
        except ValueError:
            cap = 0
        with db() as c:
            c.execute("""INSERT INTO shelters(name,location,capacity,occupied,phone,lat,lng)
                VALUES(?,?,?,?,?,?,?)""",
                (name, j.get("location", ""), cap, 0, j.get("phone", ""),
                 j.get("lat"), j.get("lng")))
        return jsonify(ok=True)

    @app.patch("/api/admin/shelters/<int:i>")
    @need("admin")
    def shelter_occ(i):
        try:
            occ = int((request.get_json(silent=True) or {}).get("occupied", 0))
        except ValueError:
            occ = 0
        with db() as c:
            c.execute("UPDATE shelters SET occupied=? WHERE id=?", (occ, i))
        return jsonify(ok=True)

    @app.delete("/api/admin/shelters/<int:i>")
    @need("admin")
    def shelter_del(i):
        with db() as c:
            c.execute("DELETE FROM shelters WHERE id=?", (i,))
        return jsonify(ok=True)