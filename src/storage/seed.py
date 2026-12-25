"""Fill the database with DEMO requests so the officer console has something to show.
Run: python -m src.storage.seed        (uses DB_PATH, default data/app.db). Names are made up."""
import json

from src.generator.samples import DRAFT, FIXED
from src.storage import db

DEMO = [  # (requester, service, text, final status, reason)
    ("Student A", "makeup_exam", "I missed my internal exam because I was unwell. How do I apply for a make-up exam?", "referred", "still invalid after 3 rounds"),
    ("Student B", "bonafide", "I need a bonafide certificate for a bank loan.", "referred", "no rules defined for service 'bonafide'"),
    ("Student C", "leave", "I need leave for three days for a family function.", "referred", "no rules defined for service 'leave'"),
    ("Student D", "makeup_exam", "Please help me apply for a make-up exam, I had fever.", "released", ""),
    ("Student E", "makeup_exam", "How do I get a make-up for the lab internal I missed?", "released", ""),
    ("Student F", "hostel_change", "I want to change my hostel room.", "queued", ""),
]


class _R:  # minimal stand-in for orchestrator.Round
    def __init__(self, n, raw, wf, violations):
        self.n, self.raw, self.violations = n, raw, violations
        self.workflow = wf


def main():
    from src.verifier.engine import verify
    from src.verifier.models import Workflow
    bad, good = Workflow(**DRAFT), Workflow(**FIXED)
    bad_v = verify(bad).violations
    for who, svc, text, status, reason in DEMO:
        rid = db.create_request(text, svc, who)
        if status == "queued":
            continue
        if status == "released":
            db.add_round(rid, _R(1, json.dumps(DRAFT), bad, bad_v))
            db.add_round(rid, _R(2, json.dumps(FIXED), good, []))
            db.finish(rid, "released", good.model_dump(), "", 2, service=svc)
        else:
            for n in (1, 2, 3):
                if svc == "makeup_exam":
                    db.add_round(rid, _R(n, json.dumps(DRAFT), bad, bad_v))
            db.finish(rid, "referred", None, reason, 3 if svc == "makeup_exam" else 0, service=svc)
    print(f"Seeded {len(DEMO)} demo requests into {db.db_path()}")


if __name__ == "__main__":
    main()
