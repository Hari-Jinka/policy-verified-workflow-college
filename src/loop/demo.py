"""Run: python -m src.loop.demo   (uses a fake LLM, no API key needed)"""
import json

from src.generator.llm_client import FakeLLM
from src.loop.orchestrator import run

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

if __name__ == "__main__":
    llm = FakeLLM([json.dumps(DRAFT), json.dumps(FIXED)])
    res = run("I missed my internal exam because I was unwell. How do I apply for a make-up exam?", llm, include_rules=False)
    for r in res.rounds:
        print(f"Round {r.n}: {'PASSED' if not r.violations else 'REJECTED'}")
        for v in r.violations:
            print(f"   {v.rule} (step {v.step}): {v.message}")
    print("Final status:", res.status.upper())
    if res.workflow:
        for s in res.workflow.steps:
            print(f"   {s.id} {s.actor:14} {s.action}  after {s.depends_on}")
