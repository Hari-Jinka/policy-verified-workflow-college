"""Scripted drafts used by the demo and by LLM_PROVIDER=fake."""
DRAFT = {"service": "makeup_exam", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form"]},
    {"id": "s2", "action": "request_approval", "actor": "hod", "depends_on": ["s1"]},
    {"id": "s3", "action": "notify_student", "actor": "system", "depends_on": ["s2"]}]}
FIXED = {"service": "makeup_exam", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form", "supporting_document"]},
    {"id": "s2", "action": "verify_documents", "actor": "office", "depends_on": ["s1"]},
    {"id": "s3", "action": "request_approval", "actor": "class_advisor", "depends_on": ["s2"]},
    {"id": "s4", "action": "request_approval", "actor": "hod", "depends_on": ["s3"]},
    {"id": "s5", "action": "notify_student", "actor": "system", "depends_on": ["s4"]}]}


RESEARCH_OK = {"service": "research_access", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["access_application_form", "recommendation_letter"], "depends_on": []},
    {"id": "s2", "action": "confirm_availability", "actor": "lab_incharge", "inputs": [], "depends_on": ["s1"]},
    {"id": "s3", "action": "request_approval", "actor": "lab_incharge", "inputs": [], "depends_on": ["s2"]},
    {"id": "s4", "action": "notify_student", "actor": "system", "inputs": [], "depends_on": ["s3"]},
    {"id": "s5", "action": "complete_induction", "actor": "lab_incharge", "inputs": [], "depends_on": ["s4"]},
    {"id": "s6", "action": "submit_completion_report", "actor": "student", "inputs": ["completion_report"], "depends_on": ["s5"]}]}

LAB_OK = {"service": "lab_booking", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "faculty", "inputs": ["lab_booking_form", "requested_slot"], "depends_on": []},
    {"id": "s2", "action": "confirm_availability", "actor": "lab_incharge", "inputs": [], "depends_on": ["s1"]},
    {"id": "s3", "action": "request_approval", "actor": "hod", "inputs": [], "depends_on": ["s2"]},
    {"id": "s4", "action": "notify_requester", "actor": "system", "inputs": [], "depends_on": ["s3"]}]}
