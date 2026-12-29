from src.verifier.engine import verify
from src.verifier.models import Workflow

DRAFT = {  # appendix B: first draft by the LLM, should fail
    "service": "makeup_exam",
    "steps": [
        {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form"]},
        {"id": "s2", "action": "request_approval", "actor": "hod", "depends_on": ["s1"]},
        {"id": "s3", "action": "notify_student", "actor": "system", "depends_on": ["s2"]},
    ],
}
REVISED = {  # appendix E: revised workflow, should pass
    "service": "makeup_exam",
    "steps": [
        {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form", "supporting_document"]},
        {"id": "s2", "action": "verify_documents", "actor": "office", "depends_on": ["s1"]},
        {"id": "s3", "action": "request_approval", "actor": "class_advisor", "depends_on": ["s2"]},
        {"id": "s4", "action": "request_approval", "actor": "hod", "depends_on": ["s3"]},
        {"id": "s5", "action": "notify_student", "actor": "system", "depends_on": ["s4"]},
    ],
}


def rules_hit(data):
    return {v.rule for v in verify(Workflow(**data)).violations}


def test_draft_fails_with_expected_rules():
    assert rules_hit(DRAFT) == {"MX-01", "MX-02", "MX-04"}


def test_revised_passes():
    assert verify(Workflow(**REVISED)).valid


def test_same_input_same_verdict():
    a = verify(Workflow(**DRAFT)).model_dump()
    assert a == verify(Workflow(**DRAFT)).model_dump()


def test_hod_before_class_advisor_breaks_order_rule():
    bad = {**REVISED, "steps": [dict(s) for s in REVISED["steps"]]}
    bad["steps"][2]["depends_on"] = ["s2"]
    bad["steps"][3]["depends_on"] = ["s2"]  # hod no longer waits for class_advisor
    assert "MX-03" in rules_hit(bad)


def test_unknown_action_is_rejected_by_structure_check():
    bad = {**REVISED, "steps": [dict(s) for s in REVISED["steps"]]}
    bad["steps"][1]["action"] = "approve_instantly"
    assert "SCHEMA-02" in rules_hit(bad)


def test_cycle_is_detected():
    bad = {**REVISED, "steps": [dict(s) for s in REVISED["steps"]]}
    bad["steps"][0]["depends_on"] = ["s5"]
    assert "SCHEMA-05" in rules_hit(bad)


LAB_GOOD = {"service": "lab_booking", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "faculty", "inputs": ["lab_booking_form", "requested_slot"]},
    {"id": "s2", "action": "confirm_availability", "actor": "lab_incharge", "depends_on": ["s1"]},
    {"id": "s3", "action": "request_approval", "actor": "hod", "depends_on": ["s2"]},
    {"id": "s4", "action": "notify_requester", "actor": "system", "depends_on": ["s3"]}]}


def test_lab_booking_valid_workflow_passes():
    assert verify(Workflow(**LAB_GOOD)).valid


def test_lab_booking_hod_before_availability_is_rejected():
    bad = {"service": "lab_booking", "steps": [
        {"id": "s1", "action": "submit_form", "actor": "faculty", "inputs": ["lab_booking_form", "requested_slot"]},
        {"id": "s2", "action": "request_approval", "actor": "hod", "depends_on": ["s1"]},
        {"id": "s3", "action": "confirm_availability", "actor": "lab_incharge", "depends_on": ["s2"]}]}
    assert rules_hit(bad) == {"LB-04"}


def test_lab_booking_wrong_actor_and_missing_input_are_caught():
    bad = {"service": "lab_booking", "steps": [
        {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["lab_booking_form"]},
        {"id": "s2", "action": "confirm_availability", "actor": "office", "depends_on": ["s1"]},
        {"id": "s3", "action": "request_approval", "actor": "hod", "depends_on": ["s2"]}]}
    assert rules_hit(bad) == {"LB-01", "LB-02", "LB-03"}


def test_lab_booking_without_hod_approval_is_rejected():
    bad = {"service": "lab_booking", "steps": LAB_GOOD["steps"][:2]}
    assert rules_hit(bad) == {"LB-05"}


def test_lab_booking_notice_before_approval_or_by_wrong_actor_is_rejected():
    bad = {"service": "lab_booking", "steps": [
        {"id": "s1", "action": "submit_form", "actor": "faculty", "inputs": ["lab_booking_form", "requested_slot"]},
        {"id": "s2", "action": "confirm_availability", "actor": "lab_incharge", "depends_on": ["s1"]},
        {"id": "s3", "action": "notify_requester", "actor": "office", "depends_on": ["s2"]},
        {"id": "s4", "action": "request_approval", "actor": "hod", "depends_on": ["s2"]}]}
    assert rules_hit(bad) == {"LB-06", "LB-07"}


RA_GOOD = {"service": "research_access", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["access_application_form", "recommendation_letter"]},
    {"id": "s2", "action": "confirm_availability", "actor": "lab_incharge", "depends_on": ["s1"]},
    {"id": "s3", "action": "request_approval", "actor": "lab_incharge", "depends_on": ["s2"]},
    {"id": "s4", "action": "notify_student", "actor": "system", "depends_on": ["s3"]}]}


def test_research_access_minimal_and_full_paths_pass():
    from src.generator.samples import RESEARCH_OK
    assert verify(Workflow(**RA_GOOD)).valid
    assert verify(Workflow(**RESEARCH_OK)).valid


def test_research_access_skipping_review_or_letter_is_rejected():
    bad = {"service": "research_access", "steps": [
        {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["access_application_form"]},
        {"id": "s2", "action": "request_approval", "actor": "lab_incharge", "depends_on": ["s1"]},
        {"id": "s3", "action": "notify_student", "actor": "system", "depends_on": ["s2"]}]}
    assert rules_hit(bad) == {"RA-01", "RA-03"}  # missing letter, and no technical review before approval
    no_review = {"service": "research_access", "steps": [
        {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["access_application_form", "recommendation_letter"]},
        {"id": "s2", "action": "request_approval", "actor": "lab_incharge", "depends_on": ["s1"]},
        {"id": "s3", "action": "notify_student", "actor": "system", "depends_on": ["s2"]}]}
    assert rules_hit(no_review) == {"RA-03"}


def test_research_access_induction_and_report_rules():
    steps = [dict(s) for s in RA_GOOD["steps"]] + [
        {"id": "s5", "action": "complete_induction", "actor": "office", "depends_on": ["s4"]},
        {"id": "s6", "action": "submit_completion_report", "actor": "student", "inputs": [], "depends_on": ["s5"]}]
    assert rules_hit({"service": "research_access", "steps": steps}) == {"RA-08", "RA-10"}
    early = {"service": "research_access", "steps": [
        {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["access_application_form", "recommendation_letter"]},
        {"id": "s2", "action": "submit_completion_report", "actor": "student", "inputs": ["completion_report"], "depends_on": ["s1"]},
        {"id": "s3", "action": "confirm_availability", "actor": "lab_incharge", "depends_on": ["s1"]},
        {"id": "s4", "action": "request_approval", "actor": "lab_incharge", "depends_on": ["s3"]}]}
    assert "RA-09" in rules_hit(early)
