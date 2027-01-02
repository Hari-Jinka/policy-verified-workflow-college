import json

from src.generator.generate import parse_workflow
from src.generator.llm_client import FakeLLM
from src.loop.demo import DRAFT, FIXED
from src.loop.orchestrator import run

REQ = "I missed my internal exam. How do I apply for a make-up exam?"


def test_draft_is_repaired_and_released_in_two_rounds():
    llm = FakeLLM([json.dumps(DRAFT), json.dumps(FIXED)])
    res = run(REQ, llm, include_rules=False)
    assert res.status == "released" and len(res.rounds) == 2
    assert {v.rule for v in res.rounds[0].violations} == {"MX-01", "MX-02", "MX-04"}
    assert "MX-01" in llm.calls[1][1]  # violations were sent back to the model


def test_valid_first_draft_needs_one_round():
    res = run(REQ, FakeLLM([json.dumps(FIXED)]), include_rules=False)
    assert res.status == "released" and len(res.rounds) == 1


def test_still_invalid_after_max_rounds_is_referred_not_released():
    res = run(REQ, FakeLLM([json.dumps(DRAFT)] * 3), max_rounds=3, include_rules=False)
    assert res.status == "referred" and res.workflow is None and len(res.rounds) == 3


def test_malformed_json_is_treated_as_violation_then_repaired():
    res = run(REQ, FakeLLM(["Sure! here you go", json.dumps(FIXED)]), include_rules=False)
    assert res.status == "released"
    assert res.rounds[0].violations[0].rule == "FORMAT-01"


def test_llm_failure_fails_closed():
    class Broken:
        def complete(self, system, user):
            raise TimeoutError("slow")
    res = run(REQ, Broken(), include_rules=False)
    assert res.status == "referred" and "LLM call failed" in res.reason


def test_unknown_service_is_rejected():
    bad = {**FIXED, "service": "free_money"}
    res = run(REQ, FakeLLM([json.dumps(bad)] * 3), include_rules=False)
    assert res.status == "referred"
    assert res.rounds[0].violations[0].rule == "SCHEMA-06"


def test_policy_hints_are_in_prompt_when_enabled():
    llm = FakeLLM([json.dumps(FIXED)])
    run(REQ, llm, service="makeup_exam", include_rules=True)
    assert "verify_documents must happen before" in llm.calls[0][0]


def test_parse_accepts_markdown_fenced_json():
    wf, err = parse_workflow("```json\n" + json.dumps(FIXED) + "\n```")
    assert err is None and wf.service == "makeup_exam"


def test_http_error_reason_shows_status_and_message(monkeypatch):
    import httpx
    from src.generator.llm_client import OpenAICompatibleLLM
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(
        401, json={"error": {"message": "Invalid API Key"}}, request=httpx.Request("POST", "http://x")))
    res = run("I missed my internal exam, how do I apply?", OpenAICompatibleLLM("http://x", "m", "SECRET-KEY"), service=None)
    assert res.status == "referred" and "HTTP 401: Invalid API Key" in res.reason and "SECRET-KEY" not in res.reason
