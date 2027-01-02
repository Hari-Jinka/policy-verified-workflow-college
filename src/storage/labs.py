"""The laboratory domain: labs, opening hours, closures, and bookings.

Every operational fact (labs, capacity, facilities, hours, closures, bookings) lives in the database.
`validate_booking` is deterministic: it decides, the LLM never does. `execute_booking` is the only code
that creates a booking, and it re-checks everything inside one transaction (the execution gate).
Double booking is impossible because each booked slot is a row with a primary key (lab, date, slot start)."""
import json
import os
from datetime import date as Date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from . import db, notify
from .database import connect


def slot_minutes():
    return max(5, int(os.getenv("SLOT_MINUTES", "30")))


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _today():
    return datetime.now(timezone.utc).date()


def parse_time(s):
    """'HH:MM' -> minutes since midnight, or None."""
    try:
        h, m = str(s).split(":")
        h, m = int(h), int(m)
        return h * 60 + m if len(str(s)) == 5 and 0 <= h < 24 and 0 <= m < 60 else None
    except (ValueError, AttributeError):
        return None


def fmt_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_date(s):
    try:
        return Date.fromisoformat(str(s)) if len(str(s)) == 10 else None
    except ValueError:
        return None


class LabError(ValueError):
    """A bad request to the lab catalogue (message is safe to show)."""


# ---- departments ---------------------------------------------------------------------------------
def create_department(code, name):
    code = code.strip().upper()
    with connect() as c:
        if c.execute(text("SELECT 1 FROM departments WHERE code=:c"), {"c": code}).first():
            raise LabError("department code already exists")
        c.execute(text("INSERT INTO departments(code,name) VALUES (:c,:n)"), dict(c=code, n=name.strip()))
        return dict(c.execute(text("SELECT * FROM departments WHERE code=:c"), {"c": code}).mappings().first())


def list_departments():
    with connect() as c:
        return [dict(r) for r in c.execute(text("SELECT * FROM departments ORDER BY name")).mappings().all()]


# ---- labs ------------------------------------------------------------------------------------------
def _check_schedule(schedule):
    by_day = {}
    for w in schedule:
        day, o, c_ = w.get("weekday"), parse_time(w.get("open_time")), parse_time(w.get("close_time"))
        if not isinstance(day, int) or not 0 <= day <= 6:
            raise LabError("weekday must be 0 (Monday) to 6 (Sunday)")
        if o is None or c_ is None or o >= c_:
            raise LabError("each opening window needs HH:MM times with open before close")
        by_day.setdefault(day, []).append((o, c_))
    for windows in by_day.values():
        windows.sort()
        for a, b in zip(windows, windows[1:]):
            if b[0] < a[1]:
                raise LabError("opening windows on the same weekday must not overlap")


def _write_children(con, lab_id, facilities, schedule):
    if facilities is not None:
        con.execute(text("DELETE FROM lab_facilities WHERE lab_id=:l"), {"l": lab_id})
        for f in dict.fromkeys(x.strip() for x in facilities if x and x.strip()):
            con.execute(text("INSERT INTO lab_facilities(lab_id,name) VALUES (:l,:n)"), dict(l=lab_id, n=f[:120]))
    if schedule is not None:
        con.execute(text("DELETE FROM lab_schedules WHERE lab_id=:l"), {"l": lab_id})
        for w in schedule:
            con.execute(text("INSERT INTO lab_schedules(lab_id,weekday,open_time,close_time) VALUES (:l,:d,:o,:c)"),
                        dict(l=lab_id, d=w["weekday"], o=w["open_time"], c=w["close_time"]))


def create_lab(data):
    code, name = (data.get("code") or "").strip().upper(), (data.get("name") or "").strip()
    if not code or not name:
        raise LabError("code and name are required")
    cap = data.get("capacity")
    if not isinstance(cap, int) or cap < 1:
        raise LabError("capacity must be a whole number of at least 1")
    mb = data.get("max_booking_minutes")
    if mb is not None and (not isinstance(mb, int) or mb < slot_minutes()):
        raise LabError("max_booking_minutes must be at least one slot")
    _check_schedule(data.get("schedule") or [])
    with connect() as c:
        if c.execute(text("SELECT 1 FROM labs WHERE code=:c"), {"c": code}).first():
            raise LabError("a lab with this code already exists")
        c.execute(text("INSERT INTO labs(code,name,department_id,location,capacity,description,incharge_user_id,"
                       "max_booking_minutes,active,created_at) VALUES (:code,:n,:d,:loc,:cap,:desc,:inc,:mb,1,:now)"),
                  dict(code=code, n=name, d=data.get("department_id"), loc=data.get("location"), cap=cap,
                       desc=data.get("description"), inc=data.get("incharge_user_id"), mb=mb, now=_now()))
        lab_id = c.execute(text("SELECT id FROM labs WHERE code=:c"), {"c": code}).scalar()
        _write_children(c, lab_id, data.get("facilities") or [], data.get("schedule") or [])
    return get_lab(lab_id)


def update_lab(lab_id, data):
    lab = get_lab(lab_id, include_inactive=True)
    if not lab:
        return None
    fields, args = [], {"i": lab_id}
    for key in ("name", "department_id", "location", "capacity", "description", "incharge_user_id", "max_booking_minutes", "active"):
        if key in data:
            fields.append(f"{key}=:{key}")
            args[key] = data[key]
    if "capacity" in data and (not isinstance(data["capacity"], int) or data["capacity"] < 1):
        raise LabError("capacity must be a whole number of at least 1")
    if "schedule" in data:
        _check_schedule(data["schedule"] or [])
    with connect() as c:
        if fields:
            c.execute(text(f"UPDATE labs SET {', '.join(fields)} WHERE id=:i"), args)
        _write_children(c, lab_id, data.get("facilities"), data.get("schedule"))
    return get_lab(lab_id, include_inactive=True)


def get_lab(lab_id, include_inactive=False):
    with connect() as c:
        row = c.execute(text("SELECT l.*, d.name AS department_name, u.name AS incharge_name FROM labs l "
                             "LEFT JOIN departments d ON d.id=l.department_id LEFT JOIN users u ON u.id=l.incharge_user_id "
                             "WHERE l.id=:i"), {"i": lab_id}).mappings().first()
        if not row or (not row["active"] and not include_inactive):
            return None
        lab = dict(row)
        lab["facilities"] = [r[0] for r in c.execute(text("SELECT name FROM lab_facilities WHERE lab_id=:i ORDER BY id"), {"i": lab_id}).all()]
        lab["schedule"] = [dict(r) for r in c.execute(text("SELECT weekday,open_time,close_time FROM lab_schedules "
                                                           "WHERE lab_id=:i ORDER BY weekday,open_time"), {"i": lab_id}).mappings().all()]
        lab["closures"] = [dict(r) for r in c.execute(text("SELECT * FROM lab_closures WHERE (lab_id=:i OR lab_id IS NULL) AND end_date>=:t "
                                                           "ORDER BY start_date"), {"i": lab_id, "t": _today().isoformat()}).mappings().all()]
    return lab


def list_labs(include_inactive=False, department_id=None):
    sql, args = "SELECT id FROM labs WHERE 1=1", {}
    if not include_inactive:
        sql += " AND active=1"
    if department_id:
        sql += " AND department_id=:d"
        args["d"] = department_id
    with connect() as c:
        ids = [r[0] for r in c.execute(text(sql + " ORDER BY name"), args).all()]
    return [get_lab(i, include_inactive=True) for i in ids]


def manages(user, lab):
    """Who may change a lab and its closures: an admin, or the lab's own in-charge."""
    return bool(lab) and ("admin" in user["roles"] or lab.get("incharge_user_id") == user["id"])


# ---- closures ----------------------------------------------------------------------------------------
def closures_on(lab_id, day):
    with connect() as c:
        rows = c.execute(text("SELECT * FROM lab_closures WHERE (lab_id=:l OR lab_id IS NULL) AND start_date<=:d AND end_date>=:d"),
                         {"l": lab_id, "d": day}).mappings().all()
    return [dict(r) for r in rows]


def add_closure(lab_id, start, end, reason, by, cancel_affected=False):
    if parse_date(start) is None or parse_date(end) is None or start > end:
        raise LabError("closure needs valid start and end dates (YYYY-MM-DD), start not after end")
    if not reason or not reason.strip():
        raise LabError("a reason is required")
    with connect() as c:
        c.execute(text("INSERT INTO lab_closures(lab_id,start_date,end_date,reason,created_by) VALUES (:l,:s,:e,:r,:by)"),
                  dict(l=lab_id, s=start, e=end, r=reason.strip()[:200], by=by))
        cid = c.execute(text("SELECT MAX(id) FROM lab_closures")).scalar()
        sql = "SELECT id FROM bookings WHERE status='confirmed' AND booking_date>=:s AND booking_date<=:e"
        args = {"s": start, "e": end}
        if lab_id is not None:
            sql += " AND lab_id=:l"
            args["l"] = lab_id
        affected = [r[0] for r in c.execute(text(sql), args).all()]
    if cancel_affected:
        for bid in affected:
            cancel_booking(bid, None, f"Lab closed: {reason.strip()}", force=True, actor=by)
    return {"id": cid, "affected_bookings": affected, "cancelled": cancel_affected}


def delete_closure(closure_id):
    with connect() as c:
        return c.execute(text("DELETE FROM lab_closures WHERE id=:i"), {"i": closure_id}).rowcount == 1


def get_closure(closure_id):
    with connect() as c:
        r = c.execute(text("SELECT * FROM lab_closures WHERE id=:i"), {"i": closure_id}).mappings().first()
    return dict(r) if r else None


# ---- availability and validation -------------------------------------------------------------------
def _booked_slots(lab_id, day, con=None):
    sql = text("SELECT slot_start FROM booking_slots WHERE lab_id=:l AND slot_date=:d")
    if con is not None:
        return {r[0] for r in con.execute(sql, {"l": lab_id, "d": day}).all()}
    with connect() as c:
        return {r[0] for r in c.execute(sql, {"l": lab_id, "d": day}).all()}


def _windows(lab, weekday):
    return [(parse_time(w["open_time"]), parse_time(w["close_time"])) for w in lab["schedule"] if w["weekday"] == weekday]


def availability(lab_id, day):
    lab = get_lab(lab_id)
    d = parse_date(day)
    if not lab or d is None:
        return None
    closed = closures_on(lab_id, day)
    booked = _booked_slots(lab_id, day)
    step, slots = slot_minutes(), []
    for o, c_ in _windows(lab, d.weekday()):
        for t in range(o, c_ - step + 1, step):
            start = fmt_time(t)
            slots.append({"start": start, "end": fmt_time(t + step),
                          "status": "closed" if closed else ("booked" if start in booked else "free")})
    return {"lab_id": lab_id, "date": day, "slot_minutes": step, "closures": closed, "slots": slots,
            "open_windows": [{"open": fmt_time(o), "close": fmt_time(c_)} for o, c_ in _windows(lab, d.weekday())]}


def roles_of(user_id):
    with connect() as c:
        row = c.execute(text("SELECT role FROM users WHERE id=:i AND active=1"), {"i": user_id}).first()
        if not row:
            return set()
        extra = {r[0] for r in c.execute(text("SELECT role FROM user_roles WHERE user_id=:i"), {"i": user_id}).all()}
    return {row[0]} | extra


def validate_booking(user_id, lab_id, day, start, end, attendees):
    """All checks a booking must pass, as [{'rule','message'}]. Empty list = allowed. Pure database reads."""
    v = []

    def bad(rule, msg):
        v.append({"rule": rule, "message": msg})

    if "faculty" not in roles_of(user_id):
        bad("LAB-07", "only active faculty members may book a laboratory")
    lab = get_lab(lab_id) if isinstance(lab_id, int) else None
    if not lab:
        bad("LAB-01", "the laboratory does not exist or is not open for booking")
        return v
    d, s, e = parse_date(day), parse_time(start), parse_time(end)
    if d is None or s is None or e is None:
        bad("LAB-02", "date must be YYYY-MM-DD and times HH:MM")
        return v
    if e <= s:
        bad("LAB-02", "the end time must be after the start time")
        return v
    step = slot_minutes()
    if s % step or e % step:
        bad("LAB-02", f"times must fall on a {step}-minute boundary")
        return v
    if d < _today():
        bad("LAB-02", "the date is in the past")
    if not isinstance(attendees, int) or attendees < 1:
        bad("LAB-05", "the number of attendees must be at least 1")
    elif attendees > lab["capacity"]:
        bad("LAB-05", f"{attendees} attendees exceed the lab capacity of {lab['capacity']}")
    if lab.get("max_booking_minutes") and e - s > lab["max_booking_minutes"]:
        bad("LAB-08", f"a booking may last at most {lab['max_booking_minutes']} minutes in this lab")
    closed = closures_on(lab_id, day)
    if closed:
        bad("LAB-03", "the lab is closed on this date: " + "; ".join(c["reason"] for c in closed))
    elif not any(o <= s and e <= c_ for o, c_ in _windows(lab, d.weekday())):
        bad("LAB-04", "the requested time is outside the lab's opening hours")
    booked = _booked_slots(lab_id, day)
    if any(fmt_time(t) in booked for t in range(s, e, step)):
        bad("LAB-06", "the lab is already booked for part of this time")
    return v


# ---- the execution gate --------------------------------------------------------------------------------
def booking_of_request(rid):
    r = db.get_request(rid)
    return json.loads(r["booking"]) if r and r.get("booking") else None


def execute_booking(rid, actor="system"):
    """Create the booking for a fully approved request. Returns (ok, message). Re-validates first, so a closure or a
    competing booking made after the approvals still stops it. Nothing is written unless everything passes."""
    r = db.get_request(rid)
    b = booking_of_request(rid)
    if not r or not b:
        return False, "this request has no booking details"
    with connect() as c:
        existing = c.execute(text("SELECT id FROM bookings WHERE request_id=:r AND status='confirmed'"), {"r": rid}).first()
    if existing:
        return True, "already booked"
    problems = validate_booking(r["user_id"], b["lab_id"], b["date"], b["start"], b["end"], b["attendees"])
    if problems:
        return False, "; ".join(p["message"] for p in problems)
    step, s, e = slot_minutes(), parse_time(b["start"]), parse_time(b["end"])
    try:
        with connect() as c:
            c.execute(text("INSERT INTO bookings(request_id,lab_id,user_id,booked_by,booking_date,start_time,end_time,attendees,"
                           "purpose,status,created_at) VALUES (:r,:l,:u,:by,:d,:s,:e,:a,:p,'confirmed',:now)"),
                      dict(r=rid, l=b["lab_id"], u=r["user_id"], by=r["requester"], d=b["date"], s=b["start"], e=b["end"],
                           a=b["attendees"], p=b.get("purpose"), now=_now()))
            bid = c.execute(text("SELECT id FROM bookings WHERE request_id=:r AND status='confirmed'"), {"r": rid}).scalar()
            for t in range(s, e, step):
                c.execute(text("INSERT INTO booking_slots(lab_id,slot_date,slot_start,booking_id) VALUES (:l,:d,:t,:b)"),
                          dict(l=b["lab_id"], d=b["date"], t=fmt_time(t), b=bid))
    except IntegrityError:
        return False, "another booking took this time first"
    notify.audit(actor, "booking.confirmed", "booking", bid, f"request {rid}, lab {b['lab_id']}, {b['date']} {b['start']}-{b['end']}")
    return True, f"booking {bid} confirmed"


def cancel_booking(booking_id, user, reason, force=False, actor=None):
    """Owner, the lab's in-charge or an admin may cancel. Returns (ok, message)."""
    with connect() as c:
        row = c.execute(text("SELECT * FROM bookings WHERE id=:i"), {"i": booking_id}).mappings().first()
    if not row:
        return False, "booking not found"
    if row["status"] != "confirmed":
        return False, "this booking is already cancelled"
    lab = get_lab(row["lab_id"], include_inactive=True)
    if not force and not (row["user_id"] == user["id"] or manages(user, lab)):
        return False, "booking not found"  # same answer as missing: do not reveal other people's bookings
    if not force and row["booking_date"] < _today().isoformat():
        return False, "a booking in the past cannot be cancelled"
    with connect() as c:
        c.execute(text("DELETE FROM booking_slots WHERE booking_id=:i"), {"i": booking_id})
        c.execute(text("UPDATE bookings SET status='cancelled', cancelled_at=:now, cancel_reason=:r WHERE id=:i"),
                  dict(now=_now(), r=reason, i=booking_id))
        c.execute(text("UPDATE requests SET stage='cancelled' WHERE id=:r"), {"r": row["request_id"]})
    who = actor or (user["name"] if user else "system")
    db.log_event(row["request_id"], who, f"Booking cancelled: {reason}")
    notify.audit(who, "booking.cancelled", "booking", booking_id, reason)
    notify.notify(row["user_id"], "Booking cancelled", f"{lab['name']} on {row['booking_date']} {row['start_time']}-{row['end_time']}: {reason}",
                  row["request_id"])
    return True, "cancelled"


def list_bookings(user_id=None, lab_id=None, status=None, limit=200, request_id=None):
    sql = ("SELECT b.*, l.name AS lab_name, l.code AS lab_code FROM bookings b JOIN labs l ON l.id=b.lab_id WHERE 1=1")
    args = {"n": limit}
    for col, key, val in (("b.user_id", "u", user_id), ("b.lab_id", "l", lab_id), ("b.status", "s", status), ("b.request_id", "r", request_id)):
        if val is not None:
            sql += f" AND {col}=:{key}"
            args[key] = val
    sql += " ORDER BY b.booking_date DESC, b.start_time DESC LIMIT :n"
    with connect() as c:
        return [dict(r) for r in c.execute(text(sql), args).mappings().all()]


def managed_lab_ids(user):
    if "admin" in user["roles"]:
        return None  # all
    with connect() as c:
        return [r[0] for r in c.execute(text("SELECT id FROM labs WHERE incharge_user_id=:u"), {"u": user["id"]}).all()]
