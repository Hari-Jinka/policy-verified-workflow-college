"""A SIMULATED model that makes controlled, random mistakes. It exists only to test the evaluation code and to try the
pipeline without an API key. Numbers produced with it say nothing about any real model, and every output says SIMULATED."""
import copy
import json
import random

from src.generator.samples import FIXED, LAB_OK, RESEARCH_OK


def _drop(wf, step_id):
    """Remove a step and re-wire anything that depended on it."""
    gone = next(s for s in wf["steps"] if s["id"] == step_id)
    wf["steps"] = [s for s in wf["steps"] if s["id"] != step_id]
    for s in wf["steps"]:
        deps = s.get("depends_on", [])
        if step_id in deps:
            s["depends_on"] = [d for d in deps if d != step_id] + gone.get("depends_on", [])


def _mistakes(wf):
    svc = wf["service"]
    ids = {s["action"] + ":" + s["actor"]: s["id"] for s in wf["steps"]}
    out = []
    if svc == "makeup_exam":
        out += [lambda w: _drop(w, ids["verify_documents:office"]),
                lambda w: _drop(w, ids["request_approval:class_advisor"]),
                lambda w: w["steps"][0].update(inputs=["makeup_form"]),
                lambda w: w["steps"][0].update(inputs=[])]
    elif svc == "research_access":
        out += [lambda w: _drop(w, ids["confirm_availability:lab_incharge"]),
                lambda w: w["steps"][0].update(inputs=["access_application_form"]),
                lambda w: next(s for s in w["steps"] if s["action"] == "complete_induction").update(actor="office"),
                lambda w: next(s for s in w["steps"] if s["action"] == "submit_completion_report").update(inputs=[])]
    else:
        out += [lambda w: _drop(w, ids["confirm_availability:lab_incharge"]),
                lambda w: next(s for s in w["steps"] if s["action"] == "confirm_availability").update(actor="office"),
                lambda w: w["steps"][0].update(inputs=["lab_booking_form"]),
                lambda w: w["steps"][0].update(actor="student")]
    return out


class SimulatedLLM:
    def __init__(self, seed=0, p_error=0.6, p_fix=0.75, p_format=0.04):
        self.rng = random.Random(seed)
        self.p_error, self.p_fix, self.p_format = p_error, p_fix, p_format
        self.current_service = None  # set by the runner so the fake knows which kind of request it is answering

    def complete(self, system, user):
        repair = "was rejected" in user
        wf = copy.deepcopy({"lab_booking": LAB_OK, "research_access": RESEARCH_OK}.get(self.current_service, FIXED))
        if not repair and self.rng.random() < self.p_format:
            return "Sure! Here is the plan: first the student submits a form, then approvals follow."
        if self.rng.random() < ((1 - self.p_fix) if repair else self.p_error):
            self.rng.choice(_mistakes(wf))(wf)
        return json.dumps(wf)
