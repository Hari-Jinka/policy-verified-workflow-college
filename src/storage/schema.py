"""All tables in one place. Portable types only (TEXT/INTEGER) so the same code runs on PostgreSQL and SQLite."""
from sqlalchemy import Column, Integer, MetaData, String, Table, Text, UniqueConstraint

metadata = MetaData()

users = Table(
    "users", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(60), nullable=False, unique=True),
    Column("name", String(80), nullable=False),
    Column("role", String(30), nullable=False),
    Column("password_hash", Text, nullable=False),
    Column("roll_no", String(40)),
    Column("active", Integer, default=1),
    Column("created_at", String(32), nullable=False),
    Column("department_id", Integer),
)

sessions = Table(
    "sessions", metadata,
    Column("token_hash", String(64), primary_key=True),
    Column("user_id", Integer, nullable=False),
    Column("created_at", String(32), nullable=False),
    Column("expires_at", String(32), nullable=False),
)

requests = Table(
    "requests", metadata,
    Column("id", String(40), primary_key=True),
    Column("text", Text, nullable=False),
    Column("service", String(60)),
    Column("status", String(20), nullable=False),
    Column("rounds_used", Integer, default=0),
    Column("workflow", Text),
    Column("reason", Text),
    Column("created_at", String(32), nullable=False),
    Column("finished_at", String(32)),
    Column("requester", String(80)),
    Column("user_id", Integer),
    Column("decision", String(20)),
    Column("decision_note", Text),
    Column("decided_by", String(80)),
    Column("decided_at", String(32)),
    Column("policy_version", Integer),  # which rule version verified the workflow
    Column("booking", Text),  # JSON: structured lab booking details (lab, date, time, attendees, purpose)
    Column("stage", String(20)),  # in_progress | completed | rejected (after a workflow is released)
)

rounds = Table(
    "rounds", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("request_id", String(40), nullable=False, index=True),
    Column("round_no", Integer, nullable=False),
    Column("raw", Text),
    Column("draft", Text),
    Column("violations", Text, nullable=False),
)

tasks = Table(
    "tasks", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("request_id", String(40), nullable=False, index=True),
    Column("step_id", String(20), nullable=False),
    Column("seq", Integer, nullable=False),
    Column("action", String(40), nullable=False),
    Column("actor", String(40), nullable=False),
    Column("inputs", Text, nullable=False),
    Column("depends_on", Text, nullable=False),
    Column("status", String(20), nullable=False),  # waiting | ready | done | rejected | cancelled
    Column("note", Text),
    Column("done_by", String(80)),
    Column("updated_at", String(32)),
    UniqueConstraint("request_id", "step_id", name="uq_task_step"),
)

documents = Table(
    "documents", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("request_id", String(40), nullable=False, index=True),
    Column("label", String(80), nullable=False),  # which required input this file satisfies
    Column("filename", String(200), nullable=False),
    Column("stored_path", Text, nullable=False),
    Column("content_type", String(80)),
    Column("size", Integer),
    Column("sha256", String(64)),
    Column("uploaded_by", String(80)),
    Column("uploaded_at", String(32), nullable=False),
)

policies = Table(
    "policies", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("service", String(60), nullable=False, index=True),
    Column("version", Integer, nullable=False),
    Column("label", String(60)),
    Column("rules", Text, nullable=False),  # JSON list
    Column("status", String(12), nullable=False),  # active | archived | draft | rejected
    Column("source", String(20)),  # manual | llm (extracted from an uploaded policy document)
    Column("source_file", String(200)),
    Column("reviewed_by", String(80)),
    Column("note", Text),
    Column("created_by", String(80)),
    Column("created_at", String(32), nullable=False),
    UniqueConstraint("service", "version", name="uq_policy_version"),
)

announcements = Table(
    "announcements", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kind", String(20), nullable=False),  # policy | notice
    Column("title", String(200), nullable=False),
    Column("body", Text),
    Column("created_by", String(80)),
    Column("created_at", String(32), nullable=False),
)

events = Table(
    "events", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("request_id", String(40), nullable=False, index=True),
    Column("ts", String(32), nullable=False),
    Column("actor", String(80)),
    Column("event", Text, nullable=False),
)


# ---- laboratory booking domain ---------------------------------------------------------------------
user_roles = Table(  # extra roles beyond users.role (a person can be faculty and lab in-charge)
    "user_roles", metadata,
    Column("user_id", Integer, primary_key=True),
    Column("role", String(30), primary_key=True),
)

departments = Table(
    "departments", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("code", String(20), nullable=False, unique=True),
    Column("name", String(120), nullable=False),
)

labs = Table(
    "labs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("code", String(30), nullable=False, unique=True),
    Column("name", String(120), nullable=False),
    Column("department_id", Integer),
    Column("location", String(160)),
    Column("capacity", Integer, nullable=False),
    Column("description", Text),
    Column("incharge_user_id", Integer),
    Column("max_booking_minutes", Integer),  # NULL = no limit
    Column("active", Integer, default=1),
    Column("created_at", String(32), nullable=False),
)

lab_facilities = Table(
    "lab_facilities", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("lab_id", Integer, nullable=False, index=True),
    Column("name", String(120), nullable=False),
)

lab_schedules = Table(  # weekly opening hours; a weekday without a row means closed
    "lab_schedules", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("lab_id", Integer, nullable=False, index=True),
    Column("weekday", Integer, nullable=False),  # 0 = Monday
    Column("open_time", String(5), nullable=False),  # HH:MM
    Column("close_time", String(5), nullable=False),
)

lab_closures = Table(  # maintenance, holidays, exams. lab_id NULL = every lab
    "lab_closures", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("lab_id", Integer, index=True),
    Column("start_date", String(10), nullable=False),
    Column("end_date", String(10), nullable=False),
    Column("reason", String(200), nullable=False),
    Column("created_by", String(80)),
)

bookings = Table(
    "bookings", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("request_id", String(40), nullable=False, index=True),
    Column("lab_id", Integer, nullable=False, index=True),
    Column("user_id", Integer),
    Column("booked_by", String(80)),
    Column("booking_date", String(10), nullable=False),
    Column("start_time", String(5), nullable=False),
    Column("end_time", String(5), nullable=False),
    Column("attendees", Integer, nullable=False),
    Column("purpose", Text),
    Column("status", String(12), nullable=False),  # confirmed | cancelled
    Column("created_at", String(32), nullable=False),
    Column("cancelled_at", String(32)),
    Column("cancel_reason", Text),
)

booking_slots = Table(  # one row per slot of a confirmed booking; the primary key makes a double booking impossible
    "booking_slots", metadata,
    Column("lab_id", Integer, primary_key=True),
    Column("slot_date", String(10), primary_key=True),
    Column("slot_start", String(5), primary_key=True),
    Column("booking_id", Integer, nullable=False, index=True),
)

notifications = Table(
    "notifications", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, nullable=False, index=True),
    Column("title", String(200), nullable=False),
    Column("body", Text),
    Column("request_id", String(40)),
    Column("read", Integer, default=0),
    Column("created_at", String(32), nullable=False),
)

audit_logs = Table(
    "audit_logs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ts", String(32), nullable=False),
    Column("actor", String(80)),
    Column("action", String(60), nullable=False),
    Column("entity", String(40)),
    Column("entity_id", String(40)),
    Column("detail", Text),
)
