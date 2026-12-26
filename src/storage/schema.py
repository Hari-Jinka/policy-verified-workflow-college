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
    Column("status", String(12), nullable=False),  # active | archived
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
