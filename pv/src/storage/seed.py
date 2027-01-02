"""Fill the database with DEMO accounts and requests so every screen has something to show.
Run: python -m src.storage.seed        (uses DATABASE_URL, or DB_PATH for SQLite). Names are made up.

Every demo account gets the password in DEMO_PASSWORD (default: demo12345). NEVER run this on a real deployment."""
import json
import os

from src.generator.samples import DRAFT, FIXED
from src.storage import db, flow, policies, users

DEMO_USERS = [  # username, name, role
    ("student1", "Student A", "student"), ("student2", "Student B", "student"),
    ("faculty1", "Dr. Faculty", "faculty"), ("office1", "Office Clerk", "office"),
    ("advisor1", "Class Advisor", "class_advisor"), ("hod1", "HOD CSE", "hod"), ("dean1", "Dean Academics", "dean"),
    ("warden1", "Hostel Warden", "warden"), ("lab1", "Lab In-charge", "lab_incharge"), ("admin1", "Demo Admin", "admin"),
]


class _R:  # minimal stand-in for orchestrator.Round
    def __init__(self, n, raw, wf, violations):
        self.n, self.raw, self.violations, self.workflow = n, raw, violations, wf


def main():
    from src.verifier.engine import verify
    from src.verifier.models import Workflow
    password = os.getenv("DEMO_PASSWORD", "demo12345")
    policies.sync_from_yaml()
    ids = {}
    for username, name, role in DEMO_USERS:
        try:
            ids[username] = users.create_user(username, name, role, password)["id"]
        except ValueError:  # already there
            ids[username] = next(u["id"] for u in users.list_users() if u["username"] == username)
    bad, good = Workflow(**DRAFT), Workflow(**FIXED)
    bad_v = verify(bad).violations

    def released(who, name, text):
        rid = db.create_request(text, "makeup_exam", name, ids[who])
        db.add_round(rid, _R(1, json.dumps(DRAFT), bad, bad_v))
        db.add_round(rid, _R(2, json.dumps(FIXED), good, []))
        db.finish(rid, "released", good.model_dump(), "", 2, service="makeup_exam", policy_version=1)
        flow.activate(rid, good.model_dump())
        return rid

    def referred(who, name, text, svc, reason, rounds=0):
        rid = db.create_request(text, svc, name, ids[who])
        for n in range(1, rounds + 1):
            db.add_round(rid, _R(n, json.dumps(DRAFT), bad, bad_v))
        db.finish(rid, "referred", None, reason, rounds, service=svc)

    released("student1", "Student A", "I missed my internal exam because I was unwell. How do I apply for a make-up exam?")
    released("student2", "Student B", "Please help me apply for a make-up exam, I had fever.")
    referred("student1", "Student A", "I need a bonafide certificate for a bank loan.", "bonafide", "no rules defined for service 'bonafide'")
    referred("student2", "Student B", "I need leave for three days for a family function.", "leave", "no rules defined for service 'leave'")
    referred("student2", "Student B", "How do I get a make-up for the lab internal I missed?", "makeup_exam", "still invalid after 3 rounds", 3)
    from src.storage import labs
    if not labs.list_labs(include_inactive=True):  # DEMO labs: invented for screens and tests, not real data
        dept = labs.create_department("DEMO", "Demo Department")
        week = [{"weekday": d, "open_time": "09:00", "close_time": "17:00"} for d in range(5)]
        inc = ids["lab1"]
        labs.create_lab({"code": "DEMO-CS1", "name": "Demo Computer Lab", "capacity": 40, "department_id": dept["id"], "location": "Demo block",
                         "facilities": ["Workstations", "Projector"], "schedule": week, "incharge_user_id": inc})
        labs.create_lab({"code": "DEMO-PH1", "name": "Demo Physics Lab", "capacity": 25, "department_id": dept["id"], "location": "Demo block",
                         "facilities": ["Oscilloscopes"], "schedule": week, "incharge_user_id": inc})
    print(f"Seeded demo users ({len(DEMO_USERS)}, password '{password}') and 5 requests into {db.db_path()}")


if __name__ == "__main__":
    main()
