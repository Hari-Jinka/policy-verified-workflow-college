"""Deterministic verifier: no LLM calls. Same input always gives the same verdict."""
import os
from pathlib import Path

import yaml

from .models import Report, Violation, Workflow

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def data_dir():
    """Folder that holds catalogue/ and rules/. Normally the project root; the evaluation sets PVW_DATA_DIR to a frozen
    snapshot so that results collected under older rules stay comparable."""
    return Path(os.environ.get("PVW_DATA_DIR") or ROOT)


def load_catalogue():
    return load_yaml(data_dir() / "catalogue" / "actions.yaml")


_RULES_PROVIDER = None


def set_rules_provider(fn):
    """Let the app supply the currently active (versioned) rules, e.g. from the database. fn(service) -> list | None."""
    global _RULES_PROVIDER
    _RULES_PROVIDER = fn


def load_rules(service):
    if _RULES_PROVIDER is not None:
        rules = _RULES_PROVIDER(service)
        if rules is not None:
            return rules
    return load_yaml(data_dir() / "rules" / f"{service}.yaml")["rules"]


RULE_FIELDS = {
    "action_before": ["action", "before"],
    "required_approvals": ["approvers"],
    "approval_order": ["first", "then"],
    "required_inputs": ["action", "inputs"],
    "action_actor": ["action", "actor"],
}


def validate_rules(rules, catalogue=None):
    """Returns a list of human-readable problems; empty means the rule set is safe to publish."""
    catalogue = catalogue or load_catalogue()
    actions, actors = set(catalogue["actions"]), set(catalogue["actors"])
    errors, seen = [], set()
    if not isinstance(rules, list) or not rules:
        return ["rules must be a non-empty list"]
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            errors.append(f"rule {i}: must be a mapping")
            continue
        rid = r.get("id")
        if not rid or not isinstance(rid, str):
            errors.append(f"rule {i}: missing id")
        elif rid in seen:
            errors.append(f"rule {rid}: duplicate id")
        seen.add(rid)
        t = r.get("type")
        if t not in RULE_FIELDS:
            errors.append(f"rule {rid or i}: unknown type '{t}' (use one of {', '.join(RULE_FIELDS)})")
            continue
        if not isinstance(r.get("message"), str) or not r["message"].strip():
            errors.append(f"rule {rid or i}: message is required")
        for f in RULE_FIELDS[t]:
            if f not in r:
                errors.append(f"rule {rid or i}: missing '{f}'")
        for key in ("action", "before"):
            if key in r and r[key] not in actions:
                errors.append(f"rule {rid or i}: unknown action '{r[key]}'")
        for key in ("actor", "first", "then"):
            if key in r and r[key] not in actors:
                errors.append(f"rule {rid or i}: unknown actor '{r[key]}'")
        for key in ("approvers",):
            if key in r:
                if not isinstance(r[key], list) or not r[key]:
                    errors.append(f"rule {rid or i}: approvers must be a list")
                else:
                    for a in r[key]:
                        if a not in actors:
                            errors.append(f"rule {rid or i}: unknown actor '{a}'")
        if "inputs" in r and (not isinstance(r["inputs"], list) or not r["inputs"]):
            errors.append(f"rule {rid or i}: inputs must be a non-empty list")
    if not errors:  # dry run so a bad rule can never crash the verifier later
        try:
            probe = Workflow(service="probe", steps=[])
            for r in rules:
                check_rule(probe, r)
        except Exception as e:  # noqa: BLE001
            errors.append(f"rule set failed a dry run: {type(e).__name__}: {e}")
    return errors


def _ancestors(wf, step_id):
    """All steps that must finish before step_id (transitive depends_on)."""
    by_id = {s.id: s for s in wf.steps}
    seen, stack = set(), list(by_id[step_id].depends_on) if step_id in by_id else []
    while stack:
        cur = stack.pop()
        if cur in seen or cur not in by_id:
            continue
        seen.add(cur)
        stack.extend(by_id[cur].depends_on)
    return seen


def check_structure(wf: Workflow, catalogue) -> list[Violation]:
    v, ids = [], [s.id for s in wf.steps]
    for sid in {i for i in ids if ids.count(i) > 1}:
        v.append(Violation(rule="SCHEMA-01", step=sid, message=f"duplicate step id {sid}"))
    for s in wf.steps:
        if s.action not in catalogue["actions"]:
            v.append(Violation(rule="SCHEMA-02", step=s.id, message=f"action '{s.action}' is not in the catalogue"))
        if s.actor not in catalogue["actors"]:
            v.append(Violation(rule="SCHEMA-03", step=s.id, message=f"actor '{s.actor}' is not allowed"))
        for d in s.depends_on:
            if d not in ids:
                v.append(Violation(rule="SCHEMA-04", step=s.id, message=f"depends_on refers to unknown step {d}"))
    if not v:
        for s in wf.steps:
            if s.id in _ancestors(wf, s.id):
                v.append(Violation(rule="SCHEMA-05", step=s.id, message="dependency cycle"))
    return v


def _approvals(wf, actor):
    return [s for s in wf.steps if s.action == "request_approval" and s.actor == actor]


def check_rule(wf: Workflow, rule: dict) -> list[Violation]:
    rid, msg, t = rule["id"], rule["message"], rule["type"]
    out = []
    if t == "action_before":
        for s in wf.steps:
            if s.action == rule["before"]:
                anc = _ancestors(wf, s.id)
                if not any(x.id in anc and x.action == rule["action"] for x in wf.steps):
                    out.append(Violation(rule=rid, step=s.id, message=msg))
    elif t == "required_approvals":
        first_appr = next((s.id for s in wf.steps if s.action == "request_approval"), None)
        for a in rule["approvers"]:
            if not _approvals(wf, a):
                out.append(Violation(rule=rid, step=first_appr, message=f"{a} approval missing"))
    elif t == "approval_order":
        firsts, thens = _approvals(wf, rule["first"]), _approvals(wf, rule["then"])
        for s in thens:
            anc = _ancestors(wf, s.id)
            if firsts and not any(f.id in anc for f in firsts):
                out.append(Violation(rule=rid, step=s.id, message=msg))
    elif t == "required_inputs":
        for s in wf.steps:
            if s.action == rule["action"]:
                for i in rule["inputs"]:
                    if i not in s.inputs:
                        out.append(Violation(rule=rid, step=s.id, message=f"required input '{i}' not listed"))
    elif t == "action_actor":
        for s in wf.steps:
            if s.action == rule["action"] and s.actor != rule["actor"]:
                out.append(Violation(rule=rid, step=s.id, message=msg))
    else:
        out.append(Violation(rule=rid, step=None, message=f"unknown rule type {t}"))
    return out


def verify(wf: Workflow, rules=None, catalogue=None) -> Report:
    """Structure first; rules only run on a structurally valid workflow."""
    catalogue = catalogue or load_catalogue()
    violations = check_structure(wf, catalogue)
    if not violations:
        for rule in (rules if rules is not None else load_rules(wf.service)):
            violations.extend(check_rule(wf, rule))
    return Report(valid=not violations, violations=violations)
