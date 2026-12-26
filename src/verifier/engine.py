"""Deterministic verifier: no LLM calls. Same input always gives the same verdict."""
from pathlib import Path

import yaml

from .models import Report, Violation, Workflow

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_catalogue():
    return load_yaml(ROOT / "catalogue" / "actions.yaml")


def load_rules(service):
    return load_yaml(ROOT / "rules" / f"{service}.yaml")["rules"]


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
