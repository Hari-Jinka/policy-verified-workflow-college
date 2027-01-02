import json

import pytest

from eval import metrics
from eval.run import CONFIG, evaluate_one, judge, main
from eval.simulated import SimulatedLLM
from src.generator.samples import DRAFT, FIXED
from src.verifier.engine import load_catalogue
from src.verifier.models import Workflow


def test_wilson_known_values():
    lo, hi = metrics.wilson(0, 10)
    assert lo == 0.0 and 0.25 < hi < 0.32
    lo, hi = metrics.wilson(5, 10)
    assert 0.23 < lo < 0.25 and 0.75 < hi < 0.77
    assert metrics.wilson(0, 0) == (0.0, 0.0)


def test_judge_catches_bad_and_accepts_good():
    cat = load_catalogue()
    assert judge(Workflow(**FIXED), "makeup_exam", cat)[0] is True
    ok, ids = judge(Workflow(**DRAFT), "makeup_exam", cat)
    assert ok is False and ids
    assert judge(Workflow(**FIXED), "bonafide", cat)[0] is None


def test_unsafe_detected_for_ai_only():
    cat = load_catalogue()
    item = {"id": "X", "service": "makeup_exam", "text": "missed exam"}
    from src.generator.llm_client import FakeLLM
    row = evaluate_one("llm_only", item, FakeLLM([json.dumps(DRAFT)]), 3, cat)
    assert row["status"] == "accepted" and row["accepted_unsafe"] is True
    row = evaluate_one("full", item, FakeLLM([json.dumps(DRAFT), json.dumps(FIXED)]), 3, cat)
    assert row["status"] == "accepted" and not row["accepted_unsafe"] and row["llm_calls"] == 2


def test_runner_end_to_end_and_resume(tmp_path):
    out = tmp_path / "r"
    main(["--simulate", "--limit", "6", "--runs", "2", "--out", str(out), "--systems", ",".join(CONFIG)])
    rows = [json.loads(x) for x in (out / "results.jsonl").read_text().splitlines()]
    assert len(rows) == 6 * 2 * len(CONFIG)
    # the central guarantee: the full system never releases a rule-breaking workflow
    assert not [r for r in rows if r["status"] == "error"], "the simulated model must never crash"
    assert not [r for r in rows if r["system"] in ("full", "full_hints") and r["accepted_unsafe"]]
    assert any(r["accepted_unsafe"] for r in rows if r["system"] == "llm_only")
    text = (out / "report.md").read_text()
    assert "SIMULATED" in text and (out / "chart_outcomes.png").exists()
    main(["--simulate", "--limit", "6", "--runs", "2", "--resume", str(out), "--systems", ",".join(CONFIG)])
    assert len((out / "results.jsonl").read_text().splitlines()) == len(rows)


def test_real_mode_refuses_fake_provider(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setattr("eval.run.load_dotenv", lambda **k: None)
    with pytest.raises(SystemExit):
        main(["--out", str(tmp_path / "x")])


def test_service_errors_are_not_counted_and_are_retried(tmp_path):
    import json as j

    from eval.metrics import is_error, summarize
    ok = {"system": "full", "request_id": "A", "run": 1, "expected_service": "makeup_exam", "status": "accepted", "reason": "",
          "rounds": 1, "llm_calls": 1, "latency_s": 1, "service_correct": True, "policy_valid": True, "violated_rules": "",
          "accepted_unsafe": False, "draft1_policy_valid": True}
    old_fail = dict(ok, request_id="B", status="referred", reason="LLM call failed: HTTP 429: slow down", policy_valid=None)
    assert is_error(old_fail) and not is_error(ok)
    s = summarize([ok, old_fail])[0]
    assert s["n"] == 1 and s["errors"] == 1


def test_retry_waits_and_counts_one_call(monkeypatch):
    from eval.run import CountingLLM
    from src.generator.llm_client import LLMError
    monkeypatch.setattr("eval.run.time.sleep", lambda s: None)

    class Flaky:
        n = 0

        def complete(self, system, user):
            Flaky.n += 1
            if Flaky.n < 3:
                raise LLMError("HTTP 429: Rate limit reached. Please try again in 1.5s.")
            return "ok"
    c = CountingLLM(Flaky())
    assert c.complete("s", "u") == "ok" and c.calls == 1 and c.retried == 2
    assert CountingLLM._wait_from("try again in 7m12.5s", 1) == 120


def test_daily_limit_stops_cleanly_and_resumes(tmp_path, monkeypatch):
    import eval.run as R
    from src.generator.llm_client import LLMError

    class Quota:
        calls = 0

        def complete(self, system, user):
            Quota.calls += 1
            if Quota.calls > 2:
                raise LLMError("HTTP 429: Rate limit reached ... on requests per day (RPD): Limit 100, Used 100, Requested 1.")
            return SimulatedLLM(seed=1).complete(system, user)
    monkeypatch.setattr(R, "make_client_from_env", lambda: Quota())
    monkeypatch.setattr("eval.run.load_dotenv", lambda **k: None)
    monkeypatch.setattr("eval.run.time.sleep", lambda s: None)
    out = tmp_path / "q"
    R.main(["--out", str(out), "--limit", "4", "--systems", "llm_only"])
    rows = [json.loads(x) for x in (out / "results.jsonl").read_text().splitlines()]
    assert 0 < len(rows) < 4 and not [r for r in rows if r["status"] == "error"]
    Quota.calls = 0
    R.main(["--out", str(out), "--limit", "4", "--systems", "llm_only", "--resume", str(out)])
    assert len((out / "results.jsonl").read_text().splitlines()) >= len(rows)


def test_max_calls_budget(tmp_path):
    out = tmp_path / "m"
    main(["--simulate", "--limit", "10", "--systems", "full", "--max-calls", "3", "--out", str(out)])
    rows = (out / "results.jsonl").read_text().splitlines()
    assert 1 <= len(rows) < 10


def test_old_runs_resume_with_frozen_rules(tmp_path, monkeypatch):
    from eval.run import choose_snapshot
    from src.verifier.engine import load_rules
    old = tmp_path / "old"; old.mkdir()
    (old / "meta.json").write_text(json.dumps({"model": "m"}))  # written before snapshots existed
    assert choose_snapshot(old, None) == "v1"
    new = tmp_path / "new"; new.mkdir()
    (new / "meta.json").write_text(json.dumps({"model": "m", "snapshot": None}))
    assert choose_snapshot(new, None) is None and choose_snapshot(tmp_path / "fresh", None) is None
    live = {r["id"] for r in load_rules("lab_booking")}
    monkeypatch.setenv("PVW_DATA_DIR", str(__import__("eval.run", fromlist=["SNAPSHOTS"]).SNAPSHOTS / "v1"))
    frozen = {r["id"] for r in load_rules("lab_booking")}
    assert "LB-07" in live and "LB-07" not in frozen
