"""Compare the full system with weaker set-ups on the same requests.

  python -m eval.run                          # real model from .env, all systems, 1 run each
  python -m eval.run --runs 3 --delay 2       # repeat 3 times, wait 2 s between model calls (free-tier friendly)
  python -m eval.run --resume eval/results/X  # continue an interrupted run
  python -m eval.run --simulate               # pipeline test with a SIMULATED model (never use these numbers)
"""
import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv

from src.generator.llm_client import LLMError, make_client_from_env
from src.loop.orchestrator import run as run_loop
from src.verifier.engine import ROOT, check_structure, load_catalogue, load_yaml, verify

from .metrics import SYSTEMS, is_error

# system -> (mode, rounds allowed: "max" or 1, give the service to the prompt?)
CONFIG = {
    "llm_only": ("none", 1, False),
    "llm_schema": ("schema", "max", False),
    "llm_prompt_rules": ("none", 1, True),
    "full": ("full", "max", False),
    "full_hints": ("full", "max", True),
}
DEFAULT_SYSTEMS = ["llm_only", "llm_schema", "llm_prompt_rules", "full"]


class CountingLLM:
    """Wraps a client: counts model calls (a retry is not a new call), waits between them, and retries rate-limit,
    server and network errors, waiting as long as the server asks."""

    def __init__(self, inner, delay=0.0, retries=8):
        self.inner, self.delay, self.retries, self.calls, self.retried = inner, delay, retries, 0, 0

    @staticmethod
    def _wait_from(msg, default):
        m = re.search(r"try again in (?:(\d+)m)?(?:([\d.]+)(ms|s))?", msg)
        if m and (m.group(1) or m.group(2)):
            secs = int(m.group(1) or 0) * 60 + (float(m.group(2)) / (1000 if m.group(3) == "ms" else 1) if m.group(2) else 0)
            return min(secs + 1.0, 120.0)
        return default

    def complete(self, system, user):
        self.calls += 1
        wait = 3.0
        for attempt in range(self.retries + 1):
            if self.delay:
                time.sleep(self.delay)
            try:
                return self.inner.complete(system, user)
            except (LLMError, httpx.TransportError) as e:
                msg = str(e)
                transient = isinstance(e, httpx.TransportError) or any(msg.startswith(f"HTTP {c}") for c in ("429", "500", "502", "503", "504"))
                if not transient or attempt == self.retries:
                    raise
                self.retried += 1
                time.sleep(self._wait_from(msg, wait))
                wait = min(wait * 2, 60)


def load_requests(path=None):
    return load_yaml(Path(path) if path else ROOT / "eval" / "dataset.yaml")["requests"]


def judge(wf, expected_service, catalogue):
    """Ground truth, independent of the system under test: structure + the YAML rules of the service the student needs.
    Returns (valid or None if there are no rules, [rule ids])."""
    try:
        rules = load_yaml(ROOT / "rules" / f"{expected_service}.yaml")["rules"]
    except FileNotFoundError:
        return None, []
    if wf is None:
        return False, ["UNPARSEABLE"]
    ids = [v.rule for v in check_structure(wf, catalogue)]
    ids += [v.rule for v in verify(wf, rules=rules, catalogue=catalogue).violations]
    ids = sorted(set(ids))
    return (not ids), ids


def evaluate_one(system, item, llm, max_rounds, catalogue):
    mode, rounds_allowed, with_hints = CONFIG[system]
    counting = CountingLLM(llm.inner if isinstance(llm, CountingLLM) else llm, getattr(llm, "delay", 0.0))
    if hasattr(counting.inner, "current_service"):
        counting.inner.current_service = item["service"]
    t0 = time.time()
    res = run_loop(item["text"], counting, service=item["service"] if with_hints else None,
                   max_rounds=max_rounds if rounds_allowed == "max" else 1, mode=mode)
    latency = time.time() - t0
    accepted = res.status == "released"
    failed = (not accepted) and res.reason.startswith("LLM call failed")  # the service, not the method, failed
    valid, ids = judge(res.workflow, item["service"], catalogue) if accepted else (None, [])
    first = res.rounds[0].workflow if res.rounds else None
    d1, _ = judge(first, item["service"], catalogue)
    return {
        "system": system, "request_id": item["id"], "expected_service": item["service"],
        "status": "accepted" if accepted else ("error" if failed else "referred"), "reason": res.reason,
        "rounds": len(res.rounds), "llm_calls": counting.calls, "retries": counting.retried, "latency_s": round(latency, 2),
        "service_correct": bool(accepted and res.workflow.service == item["service"]),
        "policy_valid": valid, "violated_rules": ";".join(ids),
        "accepted_unsafe": bool(accepted and valid is False), "draft1_policy_valid": bool(d1),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--systems", default=",".join(DEFAULT_SYSTEMS), help="comma list of: " + ", ".join(CONFIG))
    ap.add_argument("--runs", type=int, default=1, help="repeat every request this many times")
    ap.add_argument("--limit", type=int, default=0, help="only the first N requests (quick test)")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds to wait before each model call")
    ap.add_argument("--max-rounds", type=int, default=3)
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--out", default=None, help="output folder (default eval/results/<timestamp>)")
    ap.add_argument("--resume", default=None, help="existing output folder to continue")
    ap.add_argument("--simulate", action="store_true", help="SIMULATED model, only to test the pipeline")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)

    load_dotenv(override=True)
    systems = [s.strip() for s in a.systems.split(",") if s.strip()]
    bad = [s for s in systems if s not in CONFIG]
    if bad:
        ap.error(f"unknown system(s): {bad}")
    out = Path(a.resume or a.out or ROOT / "eval" / "results" / datetime.now().strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "results.jsonl"

    if a.simulate:
        from .simulated import SimulatedLLM
        inner = SimulatedLLM(seed=a.seed)
        model = "SIMULATED"
    else:
        inner = make_client_from_env()
        model = getattr(inner, "model", type(inner).__name__)
        if type(inner).__name__ == "FakeLLM":
            ap.error("LLM_PROVIDER is 'fake'. Set a real model in .env, or use --simulate for a pipeline test.")
    llm = CountingLLM(inner, a.delay)

    done = set()
    if rows_path.exists():
        for line in rows_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if not is_error(r):  # failed-by-service rows are tried again
                done.add((r["system"], r["request_id"], r["run"]))
    items = load_requests(a.dataset)
    if a.limit:
        items = items[: a.limit]
    catalogue = load_catalogue()
    (out / "meta.json").write_text(json.dumps({
        "model": model, "simulated": a.simulate, "systems": systems, "runs": a.runs, "max_rounds": a.max_rounds,
        "n_requests": len(items), "started": datetime.now().isoformat(timespec="seconds")}, indent=2), encoding="utf-8")

    total = len(systems) * len(items) * a.runs
    k = 0
    with rows_path.open("a", encoding="utf-8") as f:
        for run_no in range(1, a.runs + 1):
            for item in items:
                for system in systems:
                    k += 1
                    if (system, item["id"], run_no) in done:
                        continue
                    row = evaluate_one(system, item, llm, a.max_rounds, catalogue)
                    row["run"] = run_no
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    print(f"[{k}/{total}] {system:16} {item['id']} run{run_no} -> {row['status']}"
                          f"{' UNSAFE' if row['accepted_unsafe'] else ''} ({row['llm_calls']} calls, {row['retries']} retries)", flush=True)
    from .report import build
    build(out)
    print(f"\nDone. Open {out / 'report.md'}")


if __name__ == "__main__":
    main()
