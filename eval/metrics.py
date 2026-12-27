"""Turn per-request rows into the numbers for the report."""
import math
from collections import Counter

SYSTEMS = {  # key -> (display name, one-line meaning)
    "llm_only": ("AI only", "one model call, accepted as long as it is readable"),
    "llm_schema": ("AI + format check", "repairs structural mistakes only; ignores college rules"),
    "llm_prompt_rules": ("AI + rules in prompt", "college rules are written into the prompt, nothing checks the answer"),
    "full": ("Full system", "rule checker rejects and sends the exact violations back for repair"),
    "full_hints": ("Full system + rules in prompt", "the full system, also told the rules up front"),
}


def is_error(r):
    """The model service failed (rate limit, network ...). That says nothing about the method, so such rows are
    excluded from the comparison and retried on --resume. Also covers rows saved by the first version of the runner."""
    return r["status"] == "error" or (r["status"] == "referred" and r.get("reason", "").startswith("LLM call failed"))


def dedupe(rows):
    """Keep the newest row for every (system, request, run)."""
    last = {}
    for r in rows:
        last[(r["system"], r["request_id"], r["run"])] = r
    return list(last.values())


def wilson(k, n, z=1.96):
    """95% Wilson interval for a proportion; sensible even for tiny n or 0%/100%."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else 0.0


def summarize(rows):
    """One summary dict per system, in SYSTEMS order."""
    out = []
    for key in SYSTEMS:
        allrs = [r for r in rows if r["system"] == key]
        rs = [r for r in allrs if not is_error(r)]
        if not rs:
            continue
        n = len(rs)
        acc = [r for r in rs if r["status"] == "accepted"]
        unsafe = [r for r in acc if r["policy_valid"] is False]
        good = [r for r in acc if r["policy_valid"] is True]
        lo, hi = wilson(len(unsafe), n)
        out.append({
            "system": key, "name": SYSTEMS[key][0], "n": n, "errors": len(allrs) - n,
            "accepted_pct": 100 * len(acc) / n, "referred_pct": 100 * (n - len(acc)) / n,
            "rule_valid_pct": 100 * len(good) / n,
            "unsafe_pct": 100 * len(unsafe) / n, "unsafe_ci_low": 100 * lo, "unsafe_ci_high": 100 * hi,
            "unsafe_of_accepted_pct": 100 * len(unsafe) / len(acc) if acc else 0.0,
            "avg_rounds": _mean([r["rounds"] for r in rs]), "avg_llm_calls": _mean([r["llm_calls"] for r in rs]),
            "avg_latency_s": _mean([r["latency_s"] for r in rs]),
            "service_accuracy_pct": 100 * _mean([1.0 if r["service_correct"] else 0.0 for r in acc]) if acc else 0.0,
            "first_draft_valid_pct": 100 * _mean([1.0 if r["draft1_policy_valid"] else 0.0 for r in rs]),
        })
    return out


def by_service(rows):
    out = []
    for key in SYSTEMS:
        for svc in sorted({r["expected_service"] for r in rows}):
            rs = [r for r in rows if r["system"] == key and r["expected_service"] == svc and not is_error(r)]
            if not rs:
                continue
            n = len(rs)
            out.append({"system": key, "service": svc, "n": n,
                        "unsafe_pct": 100 * sum(r["status"] == "accepted" and r["policy_valid"] is False for r in rs) / n,
                        "referred_pct": 100 * sum(r["status"] != "accepted" for r in rs) / n,
                        "avg_rounds": _mean([r["rounds"] for r in rs])})
    return out


def rule_counts(rows, system):
    """How many requests ended with each rule violated (among accepted outputs of this system)."""
    c = Counter()
    for r in rows:
        if r["system"] == system and r["status"] == "accepted" and not is_error(r):
            for rule in filter(None, r["violated_rules"].split(";")):
                c[rule] += 1
    return c
