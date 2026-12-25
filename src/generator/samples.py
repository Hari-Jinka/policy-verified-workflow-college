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
